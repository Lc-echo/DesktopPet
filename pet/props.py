"""道具系统（R30 起；迭代 16 轮采纳项）。

激光点：纯程序绘制（零素材），完整捕猎链的第一段——出现→漂移→猫追（walk/run）
→近距扑（jump）→消失→困惑（look_around 占位，批4 confused 素材后替换）。
"""
from __future__ import annotations

import math
import random

#: 生存时间（托盘菜单文案「激光点（10s）」与 app 注入共用此值）
LASER_TTL_MS = 10_000.0


class LaserDot:
    """激光点状态：位置 + 缓慢漂移 + 生存时间。"""

    def __init__(self, x: float, y: float, ttl_ms: float = LASER_TTL_MS,
                 rng: random.Random | None = None) -> None:
        self.x = x
        self.y = y
        self.ttl_ms = ttl_ms
        self.rng = rng or random.Random()
        self._drift_angle = self.rng.uniform(0, 2 * math.pi)
        self._drift_timer = 0.0
        self._drift_speed = 22.0  # 猫基准 28px/s：可追上才会触发近距扑（r30 调参）

    def update(self, dt_ms: float) -> None:
        self.ttl_ms -= dt_ms
        self._drift_timer -= dt_ms
        if self._drift_timer <= 0:
            self._drift_timer = self.rng.uniform(300, 900)
            self._drift_angle = self.rng.uniform(0, 2 * math.pi)
        step = self._drift_speed * dt_ms / 1000.0
        self.x += math.cos(self._drift_angle) * step
        self.y += math.sin(self._drift_angle) * step

    @property
    def alive(self) -> bool:
        return self.ttl_ms > 0
