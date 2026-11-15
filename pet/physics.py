"""物理层：重力、抛物线、边界（R5 起逐轮充实）。

约定：坐标为逻辑 px，y 向下为正；猫 (x,y)=脚底中心。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Bounds:
    """可行走区域（水平 + 地面 + 顶缘）。M2：左右墙攀爬；天花板/窗口平台后续。

    ⚠ ground_y/top_y 是**构造时对初始屏的快照**，仅供测试断言用；
    运行期真源是 ScreenMap.ground_for_x/top_for_x（按 x 动态取屏，多屏正确），
    生产代码不要读这两个字段（多屏下与猫当前位置的真实地面/顶缘可能不一致）。
    """

    min_x: float
    max_x: float
    ground_y: float
    top_y: float = 0.0  # 工作区顶缘（逻辑 y）；攀爬到此脚底= top_y + CAT_HEIGHT 即到顶

    def clamp_x(self, x: float) -> float:
        return min(max(x, self.min_x), self.max_x)

    def at_left_edge(self, x: float, epsilon: float = 0.5) -> bool:
        return x <= self.min_x + epsilon

    def at_right_edge(self, x: float, epsilon: float = 0.5) -> bool:
        return x >= self.max_x - epsilon


#: 重力加速度（设计 §3.4 初值，M2 调）：px/s²
GRAVITY = 900.0
#: 跳跃初速（负=向上）：跳高 ≈ v²/2g ≈ 98px
JUMP_V0 = -420.0
#: 爬墙速度 px/s（设计 §3.4）
CLIMB_SPEED = 20.0
#: 爬墙时猫中心距屏幕边的内缩（画布宽 128、爪尖贴墙观感）
WALL_INSET = 44.0
#: 站立身高（猫顶到脚底，用于"爬到顶"判定；实测 idle bbox 高 85 + 余量）
CAT_HEIGHT = 88.0
