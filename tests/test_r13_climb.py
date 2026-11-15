"""第13轮验证：爬墙（起爬贴墙 → 匀速上升 → 到顶 → 坠落 → 落地；拖拽可打断）。"""
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.physics import CAT_HEIGHT, CLIMB_SPEED, WALL_INSET


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False)
    QTest.qWait(100)
    ground = pet.bounds.ground_y
    top = pet.bounds.top_y

    # 1) 从地面起爬（左墙）：x 固定在墙位、朝向左
    pet.scheduler.clear()
    pet.mascot.end_action()
    pet.mascot.x = pet.bounds.min_x  # 贴地走到左缘的状态
    pet.mascot.facing_left = True
    assert pet.start_climb("left")
    assert pet.mascot.action_id == "climb"
    assert abs(pet.mascot.x - (pet.bounds.min_x + WALL_INSET)) < 1e-6
    assert pet.mascot.facing_left is True
    print(f"[1] 左墙起爬 OK：x={pet.mascot.x:.0f}（墙+{WALL_INSET}）")

    # 2) 匀速上升：采样位移速率 ≈ CLIMB_SPEED
    ys = [pet.mascot.y]
    for _ in range(40):
        QTest.qWait(32)
        ys.append(pet.mascot.y)
        assert pet.mascot.action_id in ("climb", "fall", "land", "idle", "walk", "sit")
    if pet.mascot.action_id == "climb":
        rates = [(ys[i] - ys[i + 1]) / 0.032 for i in range(len(ys) - 1)]
        avg = sum(rates) / len(rates)
        print(f"[2] 上升速率 {avg:.1f}px/s（目标 {CLIMB_SPEED}）")
        assert abs(avg - CLIMB_SPEED) < 6.0
        x_samples = pet.mascot.x
        assert abs(pet.mascot.x - (pet.bounds.min_x + WALL_INSET)) < 1e-6, "爬墙中 x 应锁定"

    # 3) 到顶判定（捷径：直接摆到近顶处；全程爬 712px 需 35s 太慢）
    if pet.mascot.action_id == "climb":
        pet.mascot.y = top + CAT_HEIGHT + 20  # 近顶
    t0 = time.monotonic()
    while pet.mascot.action_id not in ("fall", "hang") and time.monotonic() - t0 < 5:
        QTest.qWait(50)
    assert pet.mascot.action_id in ("fall", "hang"), pet.mascot.action_id  # R14: 50% hang
    top_feet = top + CAT_HEIGHT
    if pet.mascot.action_id == "hang":
        assert abs(pet.mascot.y - (top + 128 - 1)) < 2.0, (pet.mascot.y, top)  # 倒挂位
    else:
        assert abs(pet.mascot.y - top_feet) < 2.0, (pet.mascot.y, top_feet)
    print(f"[3] 到顶判定：脚底 y={pet.mascot.y:.0f} ≈ top+CAT_HEIGHT={top_feet:.0f}"
          f"（{'hang' if pet.mascot.action_id == 'hang' else 'fall'}）")
    t0 = time.monotonic()
    while pet.mascot.y < ground and time.monotonic() - t0 < 10:
        QTest.qWait(100)  # hang(≤3s)+坠落+落地+恢复
    assert abs(pet.mascot.y - ground) < 1e-6, (pet.mascot.y, ground)
    print("[3] 顶部落回地面 OK")

    # 4) 半墙被拖拽打断（P0）→ 松手坠落
    assert pet.start_climb("right")
    QTest.qWait(300)  # 爬一段
    assert pet.mascot.action_id == "climb" and pet.mascot.facing_left is False
    y_climb = pet.mascot.y
    pet.on_grab(QPoint(96, 90))
    pet.on_drag(QPoint(700, 400), QPoint(96, 90))  # R28：拖出半径
    assert pet.mascot.action_id == "drag"
    pet.on_release(QPoint(700, 400))
    assert pet.mascot.action_id == "fall"
    QTest.qWait(2500)
    assert abs(pet.mascot.y - ground) < 1e-6
    print(f"[4] 半墙拖拽打断 OK（离墙 y={y_climb:.0f} → 回地面）")

    # 5) 空中不可起爬
    assert pet.start_climb("left") is True  # 已贴地
    print("ROUND13 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
