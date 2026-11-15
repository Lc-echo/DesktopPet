"""第22轮验证：edge_jump（贴缘跳跃 → 下落段腾空扒墙 → climb；拖拽打断；远缘正常落地）。"""
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.physics import WALL_INSET
from pet.scheduler import IdleScheduler, PoolEntry


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False, scheduler=IdleScheduler(
        pool={"idle": PoolEntry(1.0, 99999, 99999)}, rng=random.Random(22)))
    pet._platform_polling = False
    QTest.qWait(100)
    ground = pet.screens.ground_for_x(pet.mascot.x)

    # 1) 贴左缘跳 → 下落段扒墙 → climb
    pet.mascot.end_action()
    pet.mascot.x = pet.bounds.min_x + 40
    pet.mascot.y = ground
    pet.mascot.facing_left = True
    assert pet.jump()
    seen_climb = False
    for _ in range(120):
        QTest.qWait(16)
        if pet.mascot.action_id == "climb":
            seen_climb = True
            break
        assert pet.mascot.action_id in ("jump",), pet.mascot.action_id
    assert seen_climb
    print(f"[1] edge_jump → climb：x={pet.mascot.x:.0f} y={pet.mascot.y:.0f}（腾空扒墙）")
    assert abs(pet.mascot.x - (pet.bounds.min_x + WALL_INSET)) < 1e-6
    assert pet.mascot.y < ground - 30

    # 2) 半空扒住被拖拽打断 → fall（R28：拖出抚摸半径才算拎起）
    pet.on_grab(QPoint(96, 90), QPoint(96, 90))
    pet.on_drag(QPoint(500, 500), QPoint(96, 90))
    assert pet.mascot.action_id == "drag"
    pet.on_release(QPoint(500, 500), QPoint(96, 90))
    assert pet.mascot.action_id == "fall"
    print("[2] 半空扒墙被拖拽打断 → fall OK")

    # 3) 远离边缘跳 → 正常落地
    QTest.qWait(2500)
    pet.mascot.end_action()
    pet.mascot.x = pet.bounds.max_x - 300
    pet.mascot.y = pet.screens.ground_for_x(pet.mascot.x)
    assert pet.jump()
    assert pet._edge_grab is None
    for _ in range(120):
        QTest.qWait(16)
        if pet.mascot.action_id != "jump":
            break
    assert pet.mascot.action_id != "climb"
    print("[3] 远离边缘正常落地 OK")
    print("ROUND22 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
