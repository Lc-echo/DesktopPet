"""多显示器支持：屏幕地图 + 每列地面线（迭代 5/20 轮采纳项）。

约定：逻辑坐标；屏幕矩形来自 Qt availableGeometry（工作区，避开任务栏）。
猫沿"全局水平跨度"行走，跨屏时地面线按所在屏切换：
- 新屏地面更低 → 自然坠落（fall）；
- 新屏地面更高 → 视作墙（钳制 + 转身），不瞬移上台阶。
"""
from __future__ import annotations

from dataclasses import dataclass

from PyQt6.QtCore import QRect


@dataclass(frozen=True)
class ScreenInfo:
    """一块屏的工作区（逻辑坐标）。"""

    rect: QRect  # x, y, w, h

    @property
    def left(self) -> float:
        return float(self.rect.left())

    @property
    def right(self) -> float:
        return float(self.rect.right())

    @property
    def top(self) -> float:
        return float(self.rect.top())

    @property
    def bottom(self) -> float:
        return float(self.rect.bottom()) + 1  # 脚踩线（底缘下 1px）

    def contains_x(self, x: float) -> bool:
        return self.left <= x <= self.right


class ScreenMap:
    """全部屏幕的工作区集合（按 left 排序）。单屏时退化为旧行为。"""

    def __init__(self, rects: list[QRect]) -> None:
        if not rects:
            raise ValueError("至少需要一块屏幕")
        self.screens = [ScreenInfo(r) for r in sorted(rects, key=lambda r: r.left())]

    # -- 查询 ---------------------------------------------------------------

    @property
    def span_min_x(self) -> float:
        return min(s.left for s in self.screens)

    @property
    def span_max_x(self) -> float:
        return max(s.right for s in self.screens)

    def screen_at(self, x: float) -> ScreenInfo:
        """x 所在屏；间隙（屏间空隙）取最近屏。"""
        for s in self.screens:
            if s.contains_x(x):
                return s
        return min(self.screens, key=lambda s: min(abs(x - s.left), abs(x - s.right)))

    def ground_for_x(self, x: float) -> float:
        return self.screen_at(x).bottom

    def top_for_x(self, x: float) -> float:
        return self.screen_at(x).top

    @property
    def is_multi(self) -> bool:
        return len(self.screens) > 1

    @classmethod
    def from_qapplication(cls, app) -> "ScreenMap":  # noqa: ANN001 — Qt 类型晚绑定
        return cls([s.availableGeometry() for s in app.screens()])
