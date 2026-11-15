"""第5轮验证：边界钳制 + 走路到边自动转身（纯逻辑模拟，不开窗口）。"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.actions import default_actions
from pet.assets import load_library
from pet.physics import Bounds
from pet.state import Mascot

DT = 16  # ms，与主循环一致


def main() -> int:
    lib = load_library()
    defs = default_actions(lib)
    bounds = Bounds(min_x=64.0, max_x=936.0, ground_y=1000.0)
    m = Mascot(lib, defs, x=500.0, y=bounds.ground_y, rng=random.Random(5))
    m.start_action("walk")
    m.action.speed_scale = 1.0  # R18 变体机制后：本测试锁定基准速度（时长确定性）

    # 1) 朝左走到左缘 → 自动转身向右
    flips = 0
    last_facing = m.facing_left
    xs = []
    for _ in range(60 * 60):  # 模拟 60s
        m.tick(DT)
        m.x = bounds.clamp_x(m.x)
        if m.action_id == "walk":
            if m.facing_left and bounds.at_left_edge(m.x):
                m.facing_left = False
            elif not m.facing_left and bounds.at_right_edge(m.x):
                m.facing_left = True
        if m.facing_left != last_facing:
            flips += 1
            last_facing = m.facing_left
        xs.append(m.x)
    print(f"[1] 60s 翻转次数={flips}, x∈[{min(xs):.1f},{max(xs):.1f}], "
          f"边界=[{bounds.min_x},{bounds.max_x}]")
    assert flips >= 2, flips
    assert min(xs) >= bounds.min_x - 0.6 and max(xs) <= bounds.max_x + 0.6
    assert min(xs) <= bounds.min_x + 1.5, "应真正走到左缘"
    assert max(xs) >= bounds.max_x - 1.5, "应真正走到右缘"

    # 2) clamp 兜底：抛掷超界也被钳回
    assert bounds.clamp_x(10.0) == bounds.min_x
    assert bounds.clamp_x(9999.0) == bounds.max_x
    print("[2] clamp 钳制 OK")

    print("ROUND5 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
