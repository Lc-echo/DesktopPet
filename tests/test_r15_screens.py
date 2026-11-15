"""第15轮验证：ScreenMap（合成双屏：不同底缘的地面切换/跨度/最近屏回退）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QRect

from pet.screens import ScreenMap


def main() -> int:
    # 合成双屏：主屏 (0,0,1920,1080-40任务栏) 工作区底=1041；副屏 (1920,-100,1920,1000) 底=901
    sm = ScreenMap([
        QRect(0, 0, 1920, 1040),      # 主屏工作区：底坐标 1039 → 脚踩线 1040
        QRect(1920, -100, 1920, 1000),  # 副屏：底坐标 899 → 脚踩线 900（更高）
    ])
    print(f"[1] 跨度: [{sm.span_min_x}, {sm.span_max_x}], 多屏={sm.is_multi}")
    assert sm.span_min_x == 0.0 and sm.span_max_x == 3839.0 and sm.is_multi

    # 地面线按所在屏
    assert sm.ground_for_x(500) == 1040.0
    assert sm.ground_for_x(2500) == 900.0
    print(f"[2] 地面线: 主屏 {sm.ground_for_x(500)}, 副屏 {sm.ground_for_x(2500)}（副屏更高）")

    # 顶缘
    assert sm.top_for_x(500) == 0.0
    assert sm.top_for_x(2500) == -100.0

    # 间隙回退（两屏之间无缝时不可能，但 gap 情况取最近屏）
    sm2 = ScreenMap([QRect(0, 0, 1000, 800), QRect(1200, 0, 1000, 800)])
    near = sm2.screen_at(1100)
    # 屏1 右缘 999（距离 101）、屏2 左缘 1200（距离 100）→ 取屏2（确定性最近）
    assert near.left == 1200.0, near.left
    print(f"[3] 间隙 x=1100 → 最近屏 left={near.left}（距离 100 < 101，确定）")

    # 单屏退化
    sm3 = ScreenMap([QRect(0, 0, 1920, 1040)])
    assert not sm3.is_multi and sm3.ground_for_x(999) == 1040.0
    print("[4] 单屏退化 OK")

    # 空列表 fail fast
    try:
        ScreenMap([])
    except ValueError as e:
        print(f"[5] fail-fast OK: {e}")
    else:
        raise AssertionError("空屏幕列表应报错")

    print("ROUND15 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
