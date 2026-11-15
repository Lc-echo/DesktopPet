"""情绪系统：好感度 + 饥饿 + 原子存档（R27；迭代 5/15/28 轮采纳项）。

设计要点：
- 好感 0~100：抚摸/喂食加分，反复拎起小扣（拍打检测未实现，玩耍加分未接入）；
  解锁彩蛋（好感>60）；
- 饥饿 0~100（100=饱）：衰减慢（~每 10 分钟 -1）；饿了 → 行为权重变化 + 唯一允许
  完整喵叫的场景；喂小鱼干恢复；
- **禁止 HUD**（迭代 28 轮）：状态只经 mood_tag 文字与行为表达；
- 存档原子写（tmp + os.replace），损坏自动重建默认档（崩溃自恢复，迭代 5 轮采纳）；
- 治愈系红线（迭代 15 轮）：无惩罚/死亡——饥饿只影响行为权重，不会有负面后果。
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

#: 存档路径（项目根）
STATE_PATH = Path(__file__).resolve().parent.parent / "pet_state.json"

#: 饥饿衰减：每秒 1/600（≈10 分钟 -1）
HUNGER_DECAY_PER_SEC = 1.0 / 600.0
#: 饥饿阈值（低于此值 = "有点饿"）
HUNGRY_AT = 40.0

#: 玩耍类动作（饥饿时降权）
_PLAY_ACTIONS = frozenset({"walk", "sneak", "jump", "climb"})


class Mood:
    def __init__(self, path: Path = STATE_PATH) -> None:
        self.path = path
        self.favor = 50.0
        self.hunger = 80.0
        self._load()

    # -- 持久化（原子写 + 损坏自恢复） ---------------------------------------

    def _load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.favor = float(data.get("favor", 50.0))
            self.hunger = float(data.get("hunger", 80.0))
            self.favor = min(max(self.favor, 0.0), 100.0)
            self.hunger = min(max(self.hunger, 0.0), 100.0)
        except Exception:  # noqa: BLE001 — 损坏/缺失 → 默认档（自恢复）
            self.favor, self.hunger = 50.0, 80.0

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "favor": round(self.favor, 1),
            "hunger": round(self.hunger, 1),
            "saved_at": time.time(),
        }, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)  # 原子替换

    # -- 状态变化 ------------------------------------------------------------

    def add_favor(self, delta: float) -> None:
        self.favor = min(max(self.favor + delta, 0.0), 100.0)

    def feed(self, amount: float = 25.0) -> None:
        """喂小鱼干：饥饿恢复 + 好感小加。"""
        self.hunger = min(self.hunger + amount, 100.0)
        self.add_favor(1.0)

    def annoy(self, delta: float = 1.0) -> None:
        """反复拎起：好感小扣（无惩罚机制，仅权重影响）。

        调用点 = app.on_drag 拖出抚摸半径的瞬间（拎起一次扣一次）；
        拍打检测未实现（待 P1 反射事件接入后共用本方法）。
        """
        self.add_favor(-delta)

    def tick(self, dt_s: float) -> None:
        self.hunger = max(self.hunger - HUNGER_DECAY_PER_SEC * dt_s, 0.0)

    @property
    def is_hungry(self) -> bool:
        return self.hunger < HUNGRY_AT

    # -- 行为影响（调度因子）与表达 -------------------------------------------

    def factor(self, action_id: str) -> float:
        """调度情境因子：饥饿时玩耍类 ×0.5；好感>60 卖萌类 ×1.2。"""
        f = 1.0
        if self.is_hungry and action_id in _PLAY_ACTIONS:
            f *= 0.5
        if self.favor > 60 and action_id in ("tail_sway", "sit_look"):
            f *= 1.2
        return f

    def mood_tag(self) -> str:
        """托盘一行文字（迭代 28 轮：环境式表达 + 单行文字，禁 HUD）。"""
        if self.hunger < HUNGRY_AT:
            return "有点饿"
        if self.favor > 80:
            return "超开心"
        if self.favor > 60:
            return "开心"
        if self.favor < 25:
            return "有点小情绪"
        return "还行"
