"""装配层：窗口 + 状态机 + 主循环 + 用户交互（R4：拖拽闭环）。

坐标约定（逻辑 px）：猫 (x,y)=脚底中心；地面 = 主屏工作区底缘（任务栏上缘）。
拖拽抓点 = 后颈（脚底上方 70px，实测站立身高 85px、顶部 y≈43 推算）；松手 → 贴地 + land。
"""
from __future__ import annotations

import math
import os
import random
import time

from PyQt6.QtCore import QPoint, QTimer
from PyQt6.QtWidgets import QApplication

from pet.actions import default_actions
from pet.assets import CANVAS, load_library
from pet.physics import CAT_HEIGHT, CLIMB_SPEED, GRAVITY, Bounds, JUMP_V0, WALL_INSET
from pet.screens import ScreenMap
from pet.render import STRETCH_V_REF, transform_for
from pet.props import LASER_TTL_MS, LaserDot
from pet.sfx import Sfx
from pet.scheduler import DEFAULT_POOL, IdleScheduler, time_factor
from pet.state import Mascot
from pet.mood import Mood
from pet.tray import TrayController, make_tray_icon
from pet.windows_win import Platform, enumerate_platforms
from pet.window import SPRITE_OFFSET, LaserWindow, PetWindow

#: 逻辑帧间隔（渲染 60fps；素材帧时长由动作定义控制，两者解耦——设计 §2 主循环分离）
TICK_MS = 16
#: 拖拽抓点偏移：猫脚底中心相对光标的偏移（抓后颈 → 脚底在光标下方）
GRAB_OFFSET_DY = 70
#: 抚摸半径（R28）：按住位移 <60px=抚摸，≥60px=拎起
PET_RADIUS = 60.0
#: 贴地判定 ε：脚底 y 距屏地面 ≤ 此值视为贴地（多处共享同一语义）
GROUNDED_EPS_PX = 1.0
#: 行走爪垫音间隔（R29：极轻 tap，步频级）
STEP_SOUND_INTERVAL_MS = 380
#: 行走到屏幕缘时顺势起爬的概率（R18 生产路径；否则转身）
CLIMB_ON_EDGE_PROB = 0.35
#: 贴缘起跳判定距离（R22：距左右缘小于此值 → edge_jump 下落段扒墙）
EDGE_JUMP_DISTANCE_PX = 120
#: 激光追逐阈值：水平距离 ≥ 此值=面向走，否则近距扑（R30）
LASER_CHASE_THRESHOLD_PX = 30
#: 激光点生成随机范围（猫附近 ±X px / 上方 Y px，R30）
LASER_SPAWN_SPREAD_X = 260.0
LASER_SPAWN_SPREAD_UP = 120.0
#: 抚摸奖励节拍（R28：每 600ms 好感 +0.5 + 呼噜）
PET_REWARD_INTERVAL_MS = 600.0
#: 落地压扁脉冲衰减时长（R12）
SQUASH_DECAY_MS = 150.0
#: 存档 / 托盘 mood 标签刷新间隔（原子写，R27）
SAVE_INTERVAL_MS = 30_000
#: 真实窗口平台轮询间隔（R17：窗口开关/移动）
PLATFORM_POLL_MS = 2000
#: 半身宽 = 画布一半（水平边界：猫画布中心距可站边界的最小间隙）
HALF_CANVAS = CANVAS // 2


class PetApp:
    """单只猫的运行时。R4 起接管鼠标交互；R9 起接空闲调度器。"""

    def __init__(self, app: QApplication, *, show: bool = True,
                 scheduler: IdleScheduler | None = None,
                 screens: ScreenMap | None = None) -> None:
        self.qt = app
        self.screens = screens or ScreenMap.from_qapplication(app)
        center_x = (self.screens.span_min_x + self.screens.span_max_x) / 2  # 初始屏中心
        self.ground_y = self.screens.ground_for_x(center_x)  # 初始屏地面
        self.bounds = Bounds(
            min_x=self.screens.span_min_x + HALF_CANVAS,   # 半身宽（画布中心距边）
            max_x=self.screens.span_max_x - HALF_CANVAS,
            ground_y=self.ground_y,
            top_y=self.screens.top_for_x(center_x),
        )

        self.lib = load_library()
        self.defs = default_actions(self.lib)
        self.window = PetWindow()
        spawn_x = center_x
        self.mascot = Mascot(self.lib, self.defs, x=spawn_x, y=self.ground_y,
                             rng=scheduler.rng if scheduler else None)
        # 初始动作不手工启动：交给调度器（r7 教训——绕过调度的动作永不"到期"）

        self.window.controller = self
        self._vy = 0.0  # 垂直速度（fall 中由重力积分；设计 §3.4）
        self._squash = 0.0  # 落地压扁脉冲 [0,1]，land 期间衰减（R12）
        self._hang_remaining = 0.0  # 倒挂剩余时长（R14）
        self._grab_origin = None
        self._drag_mode = False
        self._pet_accum_ms = 0.0
        self._last_pet_reward_ms = -10_000.0
        self._rng = scheduler.rng if scheduler else random.Random()
        self._save_accum = 0.0
        self.sfx = Sfx()
        self._last_step_ms = -10_000.0
        self._platforms: list[Platform] = []  # 真实窗口平台（R17；测试可直接注入）
        self.laser: LaserDot | None = None  # R30 激光点
        self.laser_window = LaserWindow()
        self._was_chasing = False
        self._edge_grab = None  # edge_jump 意图（R22）：下落段扒墙方向，jump() 设置
        self._pre_move_x = 0.0  # 跨屏墙分支回退用（r16：移动后捕获=没回退；_tick 每 tick 刷新）
        self._platform_polling = True
        self._last_sig = None
        self._last_pos = None
        self.scheduler = scheduler or IdleScheduler()
        # 调度 v2：时段 × 情绪 组合情境因子（R26/R27）
        self.mood = Mood()
        self.scheduler.set_context_factor(
            lambda action_id: time_factor(action_id) * self.mood.factor(action_id))
        self._apply()
        if show:
            self.window.show()

        self._last = time.perf_counter()
        self._t_ms = 0.0  # 程序化动效时钟（呼吸相位；与素材帧解耦）
        self._paused = False
        self._platform_timer = QTimer(self.window)
        self._platform_timer.setInterval(PLATFORM_POLL_MS)  # 平台 2s 刷新（窗口开关/移动）
        self._platform_timer.timeout.connect(self._refresh_platforms)
        self._platform_timer.start()
        self._refresh_platforms()
        self._timer = QTimer(self.window)
        self._timer.setInterval(TICK_MS)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

        # 托盘（R9/R27）：喂小鱼干 + 暂停/继续/退出
        icon = make_tray_icon(self.lib.action_frames("idle")[0].image)
        self.tray = TrayController(
            icon,
            pause_cb=self.pause,
            resume_cb=self.resume,
            quit_cb=self.quit,
            feed_cb=self.feed_fish,
            laser_cb=self.spawn_laser,
        )
        self.tray.set_mood_tag(self.mood.mood_tag())
        if show:
            self.tray.show()

    # -- 平台（R17） ------------------------------------------------------------

    def _refresh_platforms(self) -> None:
        """枚举真实窗口平台；正在站的平台消失（窗口关闭/最小化）→ 猫坠落。"""
        if not self._platform_polling:
            return
        self._platforms = enumerate_platforms(
            self.qt.primaryScreen().devicePixelRatio(),
            exclude_titles={"DesktopPet", "Program Manager", "Windows Input Experience"},
            own_pid=os.getpid(),
        )
        m = self.mascot
        if (m.action_id in ("walk", "idle", "sit")
                and self._platform_standing(m.x, m.y) is None
                and m.y < self.screens.ground_for_x(m.x) - GROUNDED_EPS_PX):
            # 站在已消失的平台上 → 坠落
            self._to_fall("平台消失")

    def _platform_standing(self, x: float, y: float, eps: float = 3.0) -> float | None:
        """(x,y) 脚下 ±eps 内的平台站立线；无则 None。"""
        for p in self._platforms:
            if p.contains(x) and abs(p.y - y) <= eps:
                return p.y
        return None

    def _on_screen_ground(self, x: float, y: float) -> bool:
        """贴屏地面判定（不含窗口平台——平台站立由 _platform_standing 另行判定）。"""
        return y >= self.screens.ground_for_x(x) - GROUNDED_EPS_PX

    # -- 激光点（R30） ------------------------------------------------------------

    def spawn_laser(self, x: float | None = None, y: float | None = None) -> None:
        """投放激光点（默认猫附近随机位置，避开屏幕边）。ttl 见 LASER_TTL_MS。"""
        m = self.mascot
        lx = x if x is not None else m.x + self._rng.uniform(-LASER_SPAWN_SPREAD_X,
                                                             LASER_SPAWN_SPREAD_X)
        ly = y if y is not None else m.y - self._rng.uniform(0, LASER_SPAWN_SPREAD_UP)
        lx = min(max(lx, self.bounds.min_x), self.bounds.max_x)
        self.laser = LaserDot(lx, ly, ttl_ms=LASER_TTL_MS, rng=self._rng)
        self.laser_window.place(self.laser.x, self.laser.y)

    def _update_laser(self, dt_ms: float) -> None:
        """激光点：漂移、追踪行为（走→近距扑）、消失→困惑。"""
        if self.laser is None:
            return
        m = self.mascot
        self.laser.update(dt_ms)
        if not self.laser.alive:
            self.laser = None
            self.laser_window.hide()
            if self._was_chasing:
                self._was_chasing = False
                # 困惑只在地面驻留类动作上切换：空中（fall/jump）/挂壁（climb/hang）/
                # 被拎（drag）时清动作会让猫失去物理归属而悬空/脱手冻结
                # （audit 实锤：追逐中走出平台 → fall 期间激光到期 → 悬空 198px 永不落地），
                # 此时交给原动作按物理自然收尾。
                if m.action_id not in ("drag", "climb", "hang", "fall", "jump"):
                    m.end_action()
                    assert m.start_action("look_around", interrupt=False), "困惑必须可启动"
                    # 困惑接入调度：look_around loop:true，不托管则永不结束（无限困惑）
                    self.scheduler.clear()
                    self.scheduler.note("look_around")
            return
        self.laser_window.place(self.laser.x, self.laser.y)

        grounded = self._on_screen_ground(m.x, m.y)
        if not grounded or m.action_id in ("drag", "climb", "hang"):
            return  # 离地或拖拽/攀爬/倒挂时不追
        dx = self.laser.x - m.x
        adx = abs(dx)
        if adx >= LASER_CHASE_THRESHOLD_PX:
            # 追：面向红点走（托管 walk 换向；非托管动作打断接管）
            self._was_chasing = True
            m.facing_left = dx < 0
            if m.action_id != "walk":
                m.end_action()
                if not m.start_action("walk", interrupt=True):
                    return
            self.scheduler.clear()
            self.scheduler.note("walk")
        elif m.action_id != "jump":
            # 近距（<阈值）→ 扑（jump 抛物线；红点继续漂→自然循环）
            # 此处必贴地（上方 grounded 早退已保证），不再重复判定
            self._was_chasing = True
            m.end_action()
            if m.start_action("jump", interrupt=True):
                self._vy = JUMP_V0

    # -- 托盘（R9/R27） ----------------------------------------------------------

    def feed_fish(self) -> None:
        """喂小鱼干：饥饿恢复 + 好感 +1；吃完舔毛（R30 道具化前的直接喂食）。"""
        self.mood.feed()
        self.tray.set_mood_tag(self.mood.mood_tag())
        m = self.mascot
        if m.action_id in DEFAULT_POOL:  # dict 成员即键
            m.end_action()  # 先收尾:start_action 才能跳过仲裁（池动作 P3 打不断 P3）
            if m.start_action("groom", interrupt=True):
                # clear 后必须 note：loop:true 的 groom 不托管就永不到期（r7 教训，
                # 同 _update_laser 困惑分支），note 顺带按池条目武装 1400~2600ms 时长
                self.scheduler.clear()
                self.scheduler.note("groom")

    def pause(self) -> None:
        """暂停 = 冻结主循环（timer 保持运转但 early-return，画面停在当前帧）。"""
        self._paused = True
        self.tray.set_paused(True)

    def resume(self) -> None:
        self._paused = False
        self._last = time.perf_counter()  # 防暂停期间 dt 累积跳变
        self.tray.set_paused(False)

    def quit(self) -> None:
        self.qt.quit()

    @property
    def paused(self) -> bool:
        return self._paused

    # -- 主循环 --------------------------------------------------------------

    def _tick(self) -> None:
        if self._paused:
            return  # 冻结：不推进、不重绘（暂停期间 dt 由 resume 重置防跳变）
        now = time.perf_counter()
        dt_ms = min(int((now - self._last) * 1000), 100)  # 钳制：卡顿后不瞬移
        self._last = now
        m = self.mascot

        # 空闲调度 v1（R7）：贴地 + 无动作 → 无条件抽签（托管时长只决定何时结束，
        # 不决定何时开始——否则用户打断后猫会卡死在空档）；托管动作到期 → 同 tick 立即补抽
        # （r7 教训：隔 tick 补抽会留下 16ms 的 None 空档，动作流出现断档）
        grounded = (self._on_screen_ground(m.x, m.y)
                    or self._platform_standing(m.x, m.y) is not None)
        if m.action is None:
            if grounded:
                self._pick_and_start()
            else:
                # 兜底：悬空且无动作（如脚下平台消失后 loaf 族动作到期；_refresh_platforms
                # 的坠落触发只覆盖 walk/idle/sit）→ 物理完整性起 fall，防猫永久漂浮
                self._vy = 0.0
                assert m.start_action("fall"), "悬空兜底 fall 必须可启动"
        elif self.scheduler.managed(m.action_id) and self.scheduler.expired():
            m.end_action()
            if grounded:
                self._pick_and_start()

        self._update_laser(dt_ms)  # 激光点（R30）：漂移+追逐（在调度前，可覆盖托管动作）
        self.scheduler.tick(dt_ms)  # 托管时长递减（r7：漏接导致 walk 永不到期）
        self._t_ms += dt_ms
        self.mood.tick(dt_ms / 1000.0)
        self._save_accum += dt_ms
        if self._save_accum >= SAVE_INTERVAL_MS:  # 每 30s 存档一次（原子写）+ mood 标签刷新
            self._save_accum = 0.0
            self.mood.save()
            self.tray.set_mood_tag(self.mood.mood_tag())
        if self._squash > 0.0:
            self._squash = max(0.0, self._squash - dt_ms / SQUASH_DECAY_MS)  # 150ms 回弹
        self._pre_move_x = m.x  # 跨屏墙分支回退用（r16：移动后捕获=没回退）
        m.tick(dt_ms)
        self.post_physics(dt_ms)
        self._apply()

    def _pick_and_start(self) -> None:
        pick = self.scheduler.pick()
        assert self.mascot.start_action(pick, interrupt=False)
        self.scheduler.note(pick)

    # -- 跳跃（R11：双击触发；追点跳跃 M3 接入） ------------------------------

    def on_double_click(self, _pos: QPoint) -> None:
        self.jump()

    def jump(self) -> bool:
        """原地跳跃；距屏幕左右缘 <EDGE_JUMP_DISTANCE_PX 时为 edge_jump（R22：下落段扒墙攀住）。"""
        m = self.mascot
        if not self._on_screen_ground(m.x, m.y):
            return False  # 空中不二段跳
        self.scheduler.clear()
        if not m.start_action("jump"):
            return False
        self._vy = JUMP_V0
        # edge_jump 意图：贴缘起跳，下落段转 climb
        self._edge_grab = (
            "left" if m.x - self.screens.span_min_x < EDGE_JUMP_DISTANCE_PX
            else ("right" if self.screens.span_max_x - m.x < EDGE_JUMP_DISTANCE_PX else None)
        )
        return True

    # -- 爬墙/天花板（R13/R14） ------------------------------------------------

    def _start_hang(self) -> None:
        """贴到天花板倒挂：清当前动作 + vy 归零 → 画布底缘贴屏幕顶缘下 1px
        → 窗口 top = 屏幕 top-160+128+32 ≈ 0-33
        → **窗口负 y 渲染**（旧引擎缺陷的修复验证点，见 test_r14）。"""
        m = self.mascot
        m.end_action()
        self._vy = 0.0
        m.y = self.screens.top_for_x(m.x) + CANVAS - 1
        assert m.start_action("hang", interrupt=False)
        self._hang_remaining = float(self._rng.randint(1000, 3000))

    def start_climb(self, side: str, *, from_air: bool = False) -> bool:
        """开始爬墙。默认要求贴地；from_air=True 供 edge_jump 腾空扒墙（R22）。"""
        assert side in ("left", "right")
        m = self.mascot
        if not from_air and not self._on_screen_ground(m.x, m.y):
            return False  # 只能从地面开始爬
        self.scheduler.clear()
        if not m.start_action("climb", interrupt=False):
            return False
        m.facing_left = (side == "left")
        wall_x = (self.bounds.min_x + WALL_INSET) if side == "left" \
            else (self.bounds.max_x - WALL_INSET)
        m.x = wall_x
        self._vy = 0.0
        return True

    def post_physics(self, dt_ms: int) -> None:
        """每 tick 物理后处理：抛物线 + 爬墙/天花板 + **跨屏地面**（R16）+ 边界钳制 + 转身。

        地面/顶缘按当前 x 所在屏动态取值（screens.ground_for_x/top_for_x）；
        跨屏边界：前方地面更高 = 墙（停住转身），更低 = 走出边缘（fall）。
        """
        m = self.mascot
        if m.action_id in ("fall", "jump") and self._air_physics(dt_ms):
            return  # 本 tick 已切到 climb（腾空扒墙），跳过后续落点判定
        if m.action_id == "climb":
            self._climb_physics(dt_ms)
        elif m.action_id == "hang":
            self._hang_physics(dt_ms)
        m.x = self.bounds.clamp_x(m.x)
        if m.action_id == "walk":
            self._walk_after_move()

    def _landing_squash(self) -> float:
        """落地冲击 → 压扁脉冲 [0,1]（速度归一，基准与拉伸共用 STRETCH_V_REF）。"""
        return min(abs(self._vy) / STRETCH_V_REF, 1.0)

    def _to_fall(self, why: str) -> None:
        """自然收尾 → 坠落（清动作 + vy 归零防残留动量；各坠落触发点统一收口）。"""
        m = self.mascot
        m.end_action()
        self._vy = 0.0
        assert m.start_action("fall"), f"{why} fall 必须可启动"

    def _to_land(self, why: str) -> None:
        """自然收尾 → 落地压扁（清动作 + vy 归零；冲击压扁由调用方先算）。"""
        m = self.mascot
        m.end_action()
        self._vy = 0.0
        assert m.start_action("land"), f"{why} land 必须可启动"

    def _air_physics(self, dt_ms: int) -> bool:
        """抛物线积分（fall/jump 共用）。返回 True = 本 tick 已切到 climb（腾空扒墙）。"""
        m = self.mascot
        ground = self.screens.ground_for_x(m.x)
        dt_s = dt_ms / 1000.0
        prev_y = m.y
        self._vy += GRAVITY * dt_s
        m.y += self._vy * dt_s
        # edge_jump：下落段（vy>0）扒住近旁的墙 → climb（腾空攀住，猫科合理）
        if m.action_id == "jump" and self._vy > 0 and self._edge_grab is not None:
            side = self._edge_grab
            self._edge_grab = None
            m.end_action()
            self._vy = 0.0
            if self.start_climb(side, from_air=True):
                return True
        # 下落穿越平台（仅向下 vy>0；向上穿过不算）→ 站上平台
        if self._vy > 0:
            for p in self._platforms:
                if p.contains(m.x) and prev_y <= p.y <= m.y:
                    m.y = p.y
                    self._squash = self._landing_squash()
                    self._to_land("上平台")
                    break
        if m.action_id in ("fall", "jump") and m.y >= ground:
            m.y = ground
            self._squash = self._landing_squash()  # 落地冲击 → 压扁脉冲
            self._to_land("贴地")
        return False

    def _climb_physics(self, dt_ms: int) -> None:
        """爬墙垂直位移 + 到顶分支：50% 倒挂，否则坠落（R13/R14）。"""
        m = self.mascot
        top_feet = self.screens.top_for_x(m.x) + CAT_HEIGHT
        m.y -= CLIMB_SPEED * dt_ms / 1000.0
        if m.y <= top_feet:
            m.y = top_feet
            if self._rng.random() < 0.5:
                self._start_hang()
            else:
                self._to_fall("到顶")

    def _hang_physics(self, dt_ms: int) -> None:
        """倒挂计时，到期坠落（R14）。"""
        self._hang_remaining -= dt_ms
        if self._hang_remaining <= 0:
            self._to_fall("挂完")

    def _walk_after_move(self) -> None:
        """行走末端：爪垫音、到缘起爬/转身、平台贴合与走出边缘（R18）。"""
        m = self.mascot
        if self._t_ms - self._last_step_ms >= STEP_SOUND_INTERVAL_MS:  # 爪垫音（极轻，R29）
            self._last_step_ms = self._t_ms
            self.sfx.play("tap")
        # 到缘：按 CLIMB_ON_EDGE_PROB 概率顺势起爬（R18 生产路径），否则转身
        if m.facing_left and self.bounds.at_left_edge(m.x):
            if self._rng.random() < CLIMB_ON_EDGE_PROB and self.start_climb("left"):
                return
            m.facing_left = False
        elif not m.facing_left and self.bounds.at_right_edge(m.x):
            if self._rng.random() < CLIMB_ON_EDGE_PROB and self.start_climb("right"):
                return
            m.facing_left = True
        # 平台行走：脚下 ±3px 有平台 → 贴合；无平台且不在屏地面 → 走出边缘坠落
        on_platform = self._platform_standing(m.x, m.y)
        if on_platform is not None:
            m.y = on_platform
        elif not self._on_screen_ground(m.x, m.y):
            self._to_fall("走出平台边缘")
        else:
            self._walk_cross_screen(self._pre_move_x)

    def _walk_cross_screen(self, prev_x: float) -> None:
        """跨屏边界处理（R16）。y 向下为正：
        ground > 脚底（y 更大）= 地面更低 = 落差 → fall；
        ground < 脚底（y 更小）= 地面更高 = 台阶墙 → 退回转身。
        （r16 审核：条件与动作配对错了两次，最终以本注释为准）"""
        m = self.mascot
        ground = self.screens.ground_for_x(m.x)
        if m.y < ground - GROUNDED_EPS_PX:
            # 前方地面更低（ground 更大）→ 走出边缘 → 坠落
            self._to_fall("跨屏落差")
        elif m.y > ground + GROUNDED_EPS_PX:
            # 前方地面更高（ground 更小）→ 台阶墙：退回并转身
            m.x = prev_x
            m.facing_left = not m.facing_left

    def _apply(self) -> None:
        """状态机输出 → 窗口（帧 + 位置 + 程序化变换）。

        R23 闲时降帧：签名（帧名/镜像/位置/变换三位小数）未变则跳过重绘——
        idle 呼吸 sy 三位小数 ~每 7 tick 才变一格 → 有效 ~9fps；walk 每 tick
        帧/位置都变 → 保持 60fps（设计 §2 性能预算）。
        """
        cur = self.mascot.current_frame()
        sig = None
        if cur is not None:
            frame, mirrored = cur
            tf = transform_for(self.mascot.action_id, self._t_ms, SPRITE_OFFSET,
                               vy=self._vy, squash=self._squash)
            sig = (frame.name, mirrored, round(self.mascot.x, 1), round(self.mascot.y, 1),
                   round(tf.sx, 3), round(tf.sy, 3))
            if sig != self._last_sig:
                self.window.set_frame(frame, mirrored, tf)
        self._last_sig = sig
        pos_sig = (round(self.mascot.x, 1), round(self.mascot.y, 1))
        if pos_sig != self._last_pos:
            self.window.set_cat_pos(self.mascot.x, self.mascot.y)
            self._last_pos = pos_sig

    # -- 抚摸 / 拎起（R28：按住 60px 内轻揉=抚摸；拖出=拎起；迭代 10 轮 Petz 范式） --

    def on_grab(self, pos: QPoint, origin: QPoint | None = None) -> None:
        if origin is None:
            origin = pos
        self._grab_origin = origin
        self._drag_mode = False
        self._pet_accum_ms = 0.0
        self._last_pet_reward_ms = -10_000.0
        # 注意：抓住本身不打断动作（R28 抚摸语义）；坠落动量的拦截发生在
        # 拖出半径进入 drag_mode 的瞬间（on_drag 内 vy=0），此处清零无持续效果。

    def on_drag(self, pos: QPoint, origin: QPoint | None = None) -> None:
        if origin is None:
            origin = self._grab_origin if self._grab_origin is not None else pos
        dist = math.hypot(pos.x() - origin.x(), pos.y() - origin.y())
        if not self._drag_mode and dist >= PET_RADIUS:
            # 拖出抚摸半径 → 拎起（P0）；抓住瞬间清坠落动量（r28 审核：残留 vy）
            self._drag_mode = True
            self._vy = 0.0
            self.scheduler.clear()
            assert self.mascot.start_action("drag"), "拎起必须可打断一切"
            self.mood.annoy(0.5)  # 反复拎起小扣好感（mood 设计语义；仅权重影响，无惩罚）
            self.tray.set_mood_tag(self.mood.mood_tag())
        if self._drag_mode:
            self.mascot.x = float(pos.x())
            self.mascot.y = float(pos.y() + GRAB_OFFSET_DY)
            self._apply()
        else:
            # 抚摸中：每 PET_REWARD_INTERVAL_MS 好感 +0.5 + 呼噜（视觉反应帧在批4 素材）
            if self._t_ms - self._last_pet_reward_ms >= PET_REWARD_INTERVAL_MS:
                self._last_pet_reward_ms = self._t_ms
                self.mood.add_favor(0.5)
                self.sfx.play("purr")

    def on_release(self, _pos: QPoint, _origin: QPoint | None = None) -> None:
        if not self._drag_mode:
            self.sfx.purge_loop("purr")  # 抚摸结束 → 呼噜停（sfx 设计注释）
            return  # 抚摸/原地点按：不打断猫（迭代 10 轮：抚摸是持续手势）
        # 松手 = drag 自然结束（end_action，非打断）。高于地面 → fall；贴地 → land。
        m = self.mascot
        m.x = self.bounds.clamp_x(m.x)
        ground = self.screens.ground_for_x(m.x)
        if m.y < ground - GROUNDED_EPS_PX:
            self._to_fall("松手")
        else:
            m.y = ground
            self._to_land("松手")
        self._drag_mode = False
        self._apply()
