"""第18轮验证：动作参数变体（速度 ±30% rng 确定）+ walk 到缘随机起爬生产路径。"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import random

from pet.actions import default_actions
from pet.assets import load_library
from pet.scheduler import IdleScheduler, PoolEntry
from pet.state import Mascot


def main() -> int:
    lib = load_library()
    defs = default_actions(lib)

    # 1) 速度变体：确定 rng，实测位移速率在 0.7~1.3 × 28px/s
    rng = random.Random(18)
    m = Mascot(lib, defs, x=500.0, y=800.0, rng=rng)
    m.start_action("walk", interrupt=False)
    scale = m.action.speed_scale
    x0 = m.x
    for _ in range(100):
        m.tick(16)
    dt_total = 100 * 16 / 1000
    speed = abs(m.x - x0) / dt_total
    print(f"[1] speed_scale={scale:.3f} → 实测 {speed:.1f}px/s（基准 28）")
    assert 0.7 <= scale <= 1.3
    assert abs(speed - 28 * scale) < 1.0

    # 2) 变体逐实例独立（第二个实例 scale 不同或都在范围内）
    scales = set()
    for seed in range(20):
        mm = Mascot(lib, defs, x=0, y=0, rng=random.Random(seed))
        mm.start_action("walk", interrupt=False)
        scales.add(round(mm.action.speed_scale, 4))
    print(f"[2] 20 实例 {len(scales)} 个不同 scale（连续分布应有 ~20 个）")
    assert len(scales) >= 15

    # 3) 非位移动作（idle）scale 恒 1
    m2 = Mascot(lib, defs, x=0, y=0, rng=random.Random(1))
    m2.start_action("idle", interrupt=False)
    assert m2.action.speed_scale == 1.0
    print("[3] idle 无变体 OK")

    # 4) 生产路径：walk 到缘 35% 起爬（rng 种子遍历，两分支都出现）
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv)
    from pet.app import PetApp
    from pet.screens import ScreenMap
    from PyQt6.QtCore import QRect
    pet = PetApp(app, show=False, screens=ScreenMap([QRect(0, 0, 800, 800)]),
                 scheduler=IdleScheduler(pool={"walk": PoolEntry(1.0, 99999, 99999)},
                                         rng=random.Random(4)))
    climbs = flips = 0
    for trial in range(40):
        pet.mascot.end_action()
        pet.mascot.x = pet.bounds.min_x  # 左缘
        pet.mascot.y = pet.screens.ground_for_x(pet.mascot.x)
        pet.mascot.facing_left = True
        pet.mascot.start_action("walk", interrupt=False)
        pet._tick()  # 一步：到缘判定
        if pet.mascot.action_id == "climb":
            climbs += 1
            pet.mascot.end_action()
        else:
            flips += 1
            assert pet.mascot.facing_left is False
    print(f"[4] 40 次 to-edge: climb={climbs}, flip={flips}")
    assert climbs >= 3 and flips >= 3, (climbs, flips)

    print("ROUND18 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
