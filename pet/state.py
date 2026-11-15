"""状态机核心：猫的当前动作、帧推进、打断仲裁（设计 §3.2/§3.3）。

R3 范围：动作实例生命周期 + 帧推进 + 打断规则 + linear 移动；
重力/边界（R7/R6）由外部 tick 前置更新坐标后传入。
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from pet.actions import ActionDef, MOVE_LINEAR, Priority
from pet.assets import AssetLibrary, Frame


@dataclass
class ActiveAction:
    def_: ActionDef
    frame_index: int = 0
    elapsed_ms: int = 0
    #: 参数变体（迭代 17 轮采纳：同动作速度 ±30%，零素材成本制造新意）
    speed_scale: float = 1.0

    @property
    def current_frame_name(self) -> str:
        return self.def_.frames[self.frame_index]


class Mascot:
    """一只猫。tick(dt_ms) 驱动一切；输出 = 当前帧 + 朝向。"""

    def __init__(self, lib: AssetLibrary, defs: dict[str, ActionDef],
                 x: float = 0.0, y: float = 0.0,
                 rng: random.Random | None = None) -> None:
        self.lib = lib
        self.defs = defs
        self.x = x
        self.y = y
        self.facing_left = True
        self.action: ActiveAction | None = None
        self.loop_count = 0
        self._rng = rng or random.Random()
        self._frames_cache: dict[str, tuple[Frame, ...]] = {}

    # -- 动作生命周期 ------------------------------------------------------

    def start_action(self, action_id: str, *, interrupt: bool = True) -> bool:
        """启动动作。interrupt=True 时按优先级仲裁；P3 自主切换传 interrupt=False
        （只在当前动作结束后由调度触发）。返回是否接受。"""
        d = self.defs[action_id]
        if self.action is not None:
            cur = self.action.def_
            if interrupt and Priority(d.priority) > cur.interruptible_by:
                return False  # 太不紧急，不许打断
        self.action = ActiveAction(
            def_=d,
            speed_scale=self._rng.uniform(0.7, 1.3) if d.move.kind != "none" else 1.0,
        )
        self.loop_count = 0
        return True

    def end_action(self) -> None:
        """当前动作自然结束（如松手结束拖拽）。区别于被打断：不走优先级仲裁，
        动作清空后由调用方决定下一个动作。"""
        self.action = None

    def tick(self, dt_ms: int) -> None:
        """推进帧与位移。dt_ms > 0。"""
        if self.action is None:
            return
        a = self.action
        d = a.def_
        a.elapsed_ms += dt_ms

        # 位移（linear 沿朝向 × 实例速度变体；边界处理在 app 层）
        if d.move.kind == MOVE_LINEAR and d.move.speed > 0:
            dt_s = dt_ms / 1000.0
            speed = d.move.speed * self.action.speed_scale
            self.x += (-speed if self.facing_left else speed) * dt_s

        # 帧推进（支持一帧内累计多 tick；hold_ms 用逐帧值或统一值）。
        # 每推进一帧必须重算 hold：变长帧序列（如 hang 700/260）沿用旧帧时长
        # 会把后续帧按旧时长快进（audit 实测：per_frame_ms=(50,400) 时
        # tick(200) 一次跳完两帧而非停在第 2 帧）。
        while True:
            hold = d.hold_ms(a.frame_index)
            if a.elapsed_ms < hold:
                break
            a.elapsed_ms -= hold
            a.frame_index += 1
            if a.frame_index >= len(d.frames):
                if d.loop:
                    a.frame_index = 0
                    self.loop_count += 1
                else:
                    a.frame_index = len(d.frames) - 1
                    self.action = None  # 播完（on_end 由 app/调度层处理）
                    return

    # -- 输出 ---------------------------------------------------------------

    def current_frame(self) -> tuple[Frame, bool] | None:
        """(帧, 是否镜像)。镜像 = 朝右（素材朝左）。"""
        if self.action is None:
            return None
        name = self.action.current_frame_name
        return self.lib.frame(name), not self.facing_left

    @property
    def action_id(self) -> str | None:
        return self.action.def_.id if self.action else None
