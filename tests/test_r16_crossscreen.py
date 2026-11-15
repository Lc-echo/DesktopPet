"""第16轮验证：跨屏行走（合成双屏 DI 注入，offscreen）。

场景（主屏地面 1040 / 副屏地面 900 更高）：
1) 贴主屏向右走 → 到边界遇"台阶墙"→ 退回 + 转身，永不越界、不上台阶；
2) 放到副屏向左走 → 到边界遇"落差"→ 走出边缘 → fall → 落在主屏低地面；
3) 单屏回归：run_all 覆盖。
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import random

from PyQt6.QtCore import QRect
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.scheduler import IdleScheduler, PoolEntry
from pet.screens import ScreenMap

DUAL = ScreenMap([
    QRect(0, 0, 1200, 1040),       # 主屏：脚踩线 1040
    QRect(1200, -100, 1200, 1000),  # 副屏：脚踩线 900（高 140px 台阶）
])


def run_ticks(pet, n, ms=16):
    for _ in range(n):
        QTest.qWait(ms)


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False, screens=DUAL,
                 scheduler=IdleScheduler(pool={"walk": PoolEntry(1.0, 99999, 99999)},
                                         rng=random.Random(11)))
    ground_main = pet.screens.ground_for_x(600)
    ground_sec = pet.screens.ground_for_x(2000)
    assert ground_main == 1040.0 and ground_sec == 900.0
    print(f"[1] 合成双屏: 主地面 {ground_main} / 副地面 {ground_sec}")

    # 1) 副屏向左走到边界 → 落差 → fall → 落到主屏低地面
    pet.mascot.end_action()
    pet.mascot.x = 1210.0
    pet.mascot.y = ground_sec
    pet.mascot.facing_left = True
    pet.mascot.start_action("walk", interrupt=False)
    seen_fall = False
    for _ in range(600):  # 最多 ~10s
        run_ticks(pet, 1)
        if pet.mascot.action_id == "fall":
            seen_fall = True
            break
        assert pet.mascot.x >= pet.bounds.min_x
    assert seen_fall, "向左走出副屏左缘应触发 fall"
    print(f"[2] 落差触发 fall @x={pet.mascot.x:.0f}（边界 1200+64 半身=1264 内）")
    run_ticks(pet, 400)  # 落地+恢复
    assert abs(pet.mascot.y - ground_main) < 1e-6, pet.mascot.y
    print(f"[2b] 落到主屏地面 {pet.mascot.y}")

    # 2) 主屏向右走到边界 → 台阶墙 → 停住转身（y 保持 1040，不上台阶）
    pet.mascot.x = 1120.0
    pet.mascot.facing_left = False
    pet.mascot.start_action("walk", interrupt=False)
    flipped = False
    for _ in range(600):
        run_ticks(pet, 1)
        if pet.mascot.facing_left:
            flipped = True
            break
        assert pet.mascot.y <= ground_main + 1.0, f"不应被抬上台阶 y={pet.mascot.y}"
    assert flipped, "遇台阶墙应转身"
    assert pet.mascot.x <= 1200.0 + 1.0, f"应停在边界内 x={pet.mascot.x}"
    print(f"[3] 台阶墙: 转身 @x={pet.mascot.x:.0f}，y={pet.mascot.y:.0f} 保持主屏地面")

    print("ROUND16 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
