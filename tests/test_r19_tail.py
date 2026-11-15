"""第19轮验证：尾巴弹簧链（合成尾，机制级）。

1) 静止收敛：猫不动 → 尾巴各节稳定在"段长+下垂"的静态构型；
2) 惯性拖尾：猫向左走（vx<0）→ 尾巴向右甩（x 偏移 > 静态值）；
3) 限幅：极端速度偏置封顶 BIAS_MAX；
4) 角度连续：相邻节角度差有界（不折叠）。
窗口渲染叠加（真实素材到位后启用）留 M3 声音轮后联调。
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.tail import BIAS_MAX, DROOP, SEGMENT_LEN, STIFFNESS, TailSpring


def main() -> int:
    t = TailSpring()
    t.reset(100.0, 100.0)

    # 1) 静止收敛（猫 vx=0）
    for _ in range(80):
        t.update(100.0, 100.0, 0.0, 0.016)
    d1 = t.points[1][0] - t.points[0][0]
    d2 = t.points[2][0] - t.points[1][0]
    print(f"[1] 静态: p1-p0 dx={d1:.2f}（段长 {SEGMENT_LEN}）, p2-p1 dx={d2:.2f}")
    assert abs(d1 - SEGMENT_LEN) < 0.5 and abs(d2 - SEGMENT_LEN) < 0.5
    assert abs(t.points[1][1] - (t.points[0][1] + DROOP)) < 0.5

    # 2) 惯性：猫快速左移（vx=-200）→ 尾巴向右甩（比静态更靠右）
    t.reset(100.0, 100.0)
    for _ in range(40):
        t.update(100.0, 100.0, -200.0, 0.016)
    swing = t.points[2][0] - t.points[0][0]
    print(f"[2] vx=-200: p2 相对尾根 dx={swing:.2f}（静态 ≈{2 * SEGMENT_LEN}）")
    assert swing > 2 * SEGMENT_LEN + 2.0, "尾巴应向右甩"

    # 3) 限幅
    t.reset(100.0, 100.0)
    for _ in range(60):
        t.update(100.0, 100.0, -2000.0, 0.016)
    bias = t.points[1][0] - t.points[0][0] - SEGMENT_LEN
    print(f"[3] vx=-2000: 偏置 {bias:.2f} ≤ {BIAS_MAX}")
    assert bias <= BIAS_MAX + 0.5

    # 4) 角度连续
    a1 = t.angle_of(1)
    a2 = t.angle_of(2)
    print(f"[4] 角度: {math.degrees(a1):.1f}°, {math.degrees(a2):.1f}°（差 "
          f"{abs(math.degrees(a2 - a1)):.1f}°）")
    assert abs(a2 - a1) < math.radians(60), "相邻节不应折叠"

    print("ROUND19 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
