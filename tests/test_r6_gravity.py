"""第6轮验证：重力坠落（drag 松手 → fall 加速下落 → 精确落地 → land → idle）。

用 QT_QPA_PLATFORM=offscreen 无头运行（物理逻辑不依赖真实窗口）。
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import GRAB_OFFSET_DY, PetApp
from pet.scheduler import DEFAULT_POOL
from pet.physics import GRAVITY


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False)

    # 抓起 → 拖到高处 → 松手
    QTest.mousePress(pet.window, Qt.MouseButton.LeftButton, pos=QPoint(96, 90))
    pet.on_drag(QPoint(900, 500))  # 脚底 y=570，工作区底≈1039 → 高空
    pet.on_release(QPoint(900, 500))
    assert pet.mascot.action_id == "fall", pet.mascot.action_id
    y_start = pet.mascot.y
    print(f"[1] 松手进入 fall，起始脚底 y={y_start:.0f}（地面 {pet.bounds.ground_y:.0f}）")

    # 采样下落轨迹：应加速（相邻位移递增），且只增不减
    ys = [y_start]
    n = 0
    while pet.mascot.action_id == "fall" and n < 2000:
        QTest.qWait(16)
        ys.append(pet.mascot.y)
        n += 1
    assert pet.mascot.action_id == "land", pet.mascot.action_id
    steps = [ys[i + 1] - ys[i] for i in range(len(ys) - 1)]
    assert all(s >= -1e-6 for s in steps), "下落中 y 不应回退"
    assert steps[-1] > steps[0], "应加速（后段位移>前段）"
    print(f"[2] 下落 {len(ys)} 采样、末速位移 {steps[-1]:.1f}px/tick > 首段 {steps[0]:.1f}（加速✓）")

    # 精确落地
    assert abs(pet.mascot.y - pet.bounds.ground_y) < 1e-6
    print(f"[3] 精确落地 y={pet.mascot.y:.1f}")

    # 理论时长 sanity：H = y0→地面，t = sqrt(2H/g)；落地后 land 播完由调度接管（r7 起）
    h = pet.bounds.ground_y - y_start
    t_theory = (2 * h / GRAVITY) ** 0.5
    QTest.qWait(600)
    assert pet.mascot.action_id in tuple(DEFAULT_POOL) + ("land",)  # R20: 9 动作池, pet.mascot.action_id
    print(f"[4] H={h:.0f}px 理论坠落 {t_theory:.2f}s（g={GRAVITY:.0f}），落地后进入调度流"
          f"（{pet.mascot.action_id}）")

    # 空中抓住：fall 被 P0 drag 打断且 vy 归零
    pet.on_grab(QPoint(500, 500))
    pet.on_drag(QPoint(500, 400))
    pet.on_release(QPoint(500, 400))
    assert pet.mascot.action_id == "fall"
    QTest.qWait(30)
    QTest.mousePress(pet.window, Qt.MouseButton.LeftButton, pos=QPoint(96, 90))
    QTest.qWait(30)
    pet.on_drag(QPoint(500, 300), QPoint(96, 90))  # R28：拖出半径=拎起
    QTest.qWait(30)
    assert pet.mascot.action_id == "drag" and pet._vy == 0.0
    print("[5] 空中抓住 → vy 归零 + drag OK")

    # 拖到地面以下松手 → 直接 land（不 fall）
    pet.on_drag(QPoint(900, 1500))  # 脚底 1570 > 地面
    pet.on_release(QPoint(900, 1500))
    assert pet.mascot.action_id == "land" and pet.mascot.y == pet.bounds.ground_y
    print("[6] 低空松手直接 land OK")

    QTest.qWait(300)
    print("ROUND6 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
