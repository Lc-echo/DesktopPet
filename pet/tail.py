"""尾巴弹簧系统（R19，迭代 27 轮采纳项）。

设计：独立尾素材贴猫身后 z 序，2 节弹簧链跟随猫的运动（惯性拖尾）。
素材现状：真实尾巴素材在批5（未生成）——本机制用合成尾验证，
素材到位后 assets.py 增加载入点即可，无需改物理。

模型（follow-the-leader + 惯性偏置）：
- p0 = 尾根（贴在猫画布内尾根锚点，随猫移动）；
- 每节 pi 目标 = p(i-1) + 固定段向量；实际位置以弹簧系数 k 追赶目标，
  并叠加"猫速度的反向偏置"（猫往右走尾巴甩向左）与轻微下垂；
- 收敛后静止（猫停下尾巴自然垂落）。
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

#: 尾根锚点（画布内坐标：站立帧尾根≈右侧中部偏下；素材到位后按帧校准）
TAIL_ROOT_IN_CANVAS = (124.0, 96.0)
#: 段长（逻辑 px）
SEGMENT_LEN = 9.0
#: 弹簧追赶系数（0~1，越大越硬）
STIFFNESS = 0.35
#: 猫速度→尾巴偏置的映射系数（px/s → px 偏置）
VELOCITY_BIAS = 0.06
#: 最大偏置
BIAS_MAX = 14.0
#: 下垂（每节向下 px）
DROOP = 3.0


@dataclass
class TailSpring:
    """2 节尾巴弹簧。points[0]=尾根（直接跟随猫）。"""

    # 列表推导生成独立内层列表：[[0.0, 0.0]] * 3 会让三节共享同一引用，一旦原地修改就串节
    points: list[list[float]] = field(default_factory=lambda: [[0.0, 0.0] for _ in range(3)])
    n_segments: int = 2

    def reset(self, root_x: float, root_y: float) -> None:
        self.points = [[root_x + i * SEGMENT_LEN, root_y + i * DROOP]
                       for i in range(self.n_segments + 1)]

    def update(self, root_x: float, root_y: float, cat_vx: float, dt_s: float) -> None:
        """尾根跟随猫 + 弹簧链追赶。dt_s 用于速度偏置的稳定化。"""
        vx = max(-BIAS_MAX, min(VELOCITY_BIAS * cat_vx, BIAS_MAX))
        # 尾根 = 猫画布内锚点（屏幕坐标由调用方换算）
        self.points[0] = [root_x, root_y]
        for i in range(1, self.n_segments + 1):
            px, py = self.points[i - 1]
            # 段方向：向猫后方（朝左尾在右）+ 速度偏置 + 下垂
            tx = px + SEGMENT_LEN - vx  # 尾巴朝右后方，速度反方向偏置
            ty = py + DROOP
            cur_x, cur_y = self.points[i]
            # 弹簧追赶
            self.points[i] = [
                cur_x + (tx - cur_x) * STIFFNESS,
                cur_y + (ty - cur_y) * STIFFNESS,
            ]

    def angle_of(self, i: int) -> float:
        """第 i 节相对水平面的角度（弧度，向下为正）。"""
        ax, ay = self.points[i - 1]
        bx, by = self.points[i]
        return math.atan2(by - ay, bx - ax)
