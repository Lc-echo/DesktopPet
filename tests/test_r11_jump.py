"""第11轮验证：跳跃抛物线（双击触发 → JUMP_V0 起跳 → 重力回落 → land → 恢复）。"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.physics import GRAVITY, JUMP_V0


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False)
    ground = pet.bounds.ground_y
    QTest.qWait(100)

    # 1) 贴地起跳成功
    assert pet.jump(), "贴地应可起跳"
    assert pet.mascot.action_id == "jump"
    assert abs(pet._vy - JUMP_V0) < 1e-9
    print(f"[1] 起跳 vy={pet._vy:.0f}（JUMP_V0）")

    # 2) 轨迹：先升后降，跳高 ≈ v²/2g = 98px（容差 8%），最终精确落地
    ys = [pet.mascot.y]
    t0 = time.monotonic()
    while pet.mascot.action_id == "jump" and time.monotonic() - t0 < 5:
        QTest.qWait(16)
        ys.append(pet.mascot.y)
    apex = ground - min(ys)
    t_air = time.monotonic() - t0
    t_theory = -2 * JUMP_V0 / GRAVITY
    print(f"[2] 跳高 {apex:.1f}px（理论 {-(JUMP_V0**2)/(2*GRAVITY):.1f}），滞空 {t_air:.2f}s"
          f"（理论 {t_theory:.2f}s）")
    assert abs(apex - 98) <= 8, apex
    assert abs(t_air - t_theory) <= 0.25
    assert pet.mascot.action_id == "land" and abs(pet.mascot.y - ground) < 1e-6
    print("[3] 落地 → land 精确贴地 OK")

    # 3) 空中不可二段跳
    assert pet.jump() is True  # 已落地，可跳
    QTest.qWait(60)
    assert pet.mascot.action_id == "jump"
    mid = pet.mascot.y
    assert pet.jump() is False, "空中不应二段跳"
    QTest.qWait(900)
    assert abs(pet.mascot.y - ground) < 1e-6
    print("[4] 空中二段跳拒绝 OK")

    # 4) 走路中双击 → 跳跃打断（P1 打断托管动作）
    pet.mascot.end_action()
    QTest.qWait(50)  # 调度抽签（可能 walk/idle/sit）
    before = pet.mascot.action_id
    assert pet.jump(), f"从 {before} 应可起跳"
    print(f"[5] 从 {before} 打断起跳 OK")

    QTest.qWait(400)
    print("ROUND11 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
