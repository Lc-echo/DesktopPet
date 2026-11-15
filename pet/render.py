"""程序化动效层：微动（呼吸）与挤压拉伸的变换参数（设计 §3.3 程序化动画层）。

原则（迭代 6/7 轮采纳）：
- 素材帧管姿势，程序管"活着"——所有停驻状态禁止纯静止帧；
- 变换以**脚底为枢轴**（贴地动作缩放时脚不悬浮），window.paintEvent 应用。
- 帧率无关：参数只由 (动作, 累计时间) 决定，纯函数可测。
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from pet.assets import CANVAS

#: 呼吸：±1.5% 身高缩放（迭代 6 轮采纳值），周期 ~2.4s（猫静息呼吸 ~25 次/分）
BREATHE_AMP = 0.015
BREATHE_PERIOD_MS = 2400.0

#: 停驻动作集合（应用呼吸；移动/悬空动作不呼吸）
BREATHING_ACTIONS = frozenset({"idle", "sit"})


@dataclass(frozen=True)
class SpriteTransform:
    """绘制变换：以画布内脚底枢轴缩放。sx/sy=1 表示原样。"""

    sx: float = 1.0
    sy: float = 1.0
    #: 枢轴在窗口内的坐标 = 帧画布偏移 + (画布中心x, 画布底缘y)
    pivot_x: float = 0.0
    pivot_y: float = 0.0


#: 拉伸/压扁参数（迭代 7 轮：跳起拉伸、落地压扁；面积近似守恒 sx·sy≈1）
STRETCH_MAX = 0.25      # sy 最大附加拉伸（|vy|=900 量级时封顶）
STRETCH_V_REF = 700.0   # 参考速度 px/s
#: 拉伸生效的速度下限 px/s（低于此值视为无速度，免得贴地微动也变形）
STRETCH_MIN_VY = 40.0
SQUASH_DEPTH = 0.10     # 落地瞬间压扁深度（sy *= 1-depth）
STRETCH_ACTIONS = frozenset({"jump", "fall"})


def feet_pivot(offset_x: int, offset_y: int) -> tuple[float, float]:
    """画布在窗口内偏移 → 脚底枢轴（画布底缘中点）。"""
    return (offset_x + CANVAS / 2, offset_y + CANVAS)


def breathe_scale(action_id: str | None, t_ms: float) -> float:
    """呼吸系数：停驻动作 1±AMP 正弦（半余弦整流：只在 1.0~1+AMP 之间起伏，
    避免"缩小到比原画矮"造成脚底穿模观感）；其他动作 1.0。"""
    if action_id not in BREATHING_ACTIONS:
        return 1.0
    phase = (t_ms % BREATHE_PERIOD_MS) / BREATHE_PERIOD_MS * 2.0 * math.pi
    return 1.0 + BREATHE_AMP * (0.5 - 0.5 * math.cos(phase))


def transform_for(action_id: str | None, t_ms: float, offset: tuple[int, int],
                  vy: float = 0.0, squash: float = 0.0) -> SpriteTransform:
    """当前变换参数：呼吸（停驻）+ 拉伸（空中，按 |vy|）+ 压扁脉冲（落地 s∈[0,1]）。"""
    sy = breathe_scale(action_id, t_ms)
    sx = 1.0
    if action_id in STRETCH_ACTIONS and abs(vy) > STRETCH_MIN_VY:
        k = min(abs(vy) / STRETCH_V_REF, 1.0) * STRETCH_MAX
        sy *= 1.0 + k
        sx *= 1.0 / (1.0 + k)  # 面积精确守恒（r12 审核：1-0.6k 补偿不成立）
    if squash > 0.0:
        s = min(squash, 1.0)
        sy *= 1.0 - SQUASH_DEPTH * s
        sx *= 1.0 + SQUASH_DEPTH * 0.8 * s
    px, py = feet_pivot(*offset)
    return SpriteTransform(sx=sx, sy=sy, pivot_x=px, pivot_y=py)
