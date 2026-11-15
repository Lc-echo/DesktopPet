"""第23轮验证：闲时降帧（idle ~10fps 重绘、walk 60fps、无变化零重绘）。"""
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.scheduler import IdleScheduler, PoolEntry


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False, scheduler=IdleScheduler(
        pool={"idle": PoolEntry(1.0, 99999, 99999)}, rng=random.Random(23)))
    pet._platform_polling = False

    calls = {"n": 0}
    orig = pet.window.set_frame
    def counted(*a, **k):
        calls["n"] += 1
        return orig(*a, **k)
    pet.window.set_frame = counted

    # idle 3s：呼吸三位小数 ~每 7 tick 一格 → 期望 ≤60 次而非 180
    pet.mascot.end_action()
    pet.mascot.start_action("idle", interrupt=False)
    calls["n"] = 0
    for _ in range(180):
        QTest.qWait(16)
    idle_calls = calls["n"]
    print(f"[1] idle 3s set_frame {idle_calls} 次（期望 15~60，≈10fps）")
    assert 15 <= idle_calls <= 60, idle_calls

    # walk 1s：帧+位置每 tick 变 → 保持 ~60fps
    pet.mascot.end_action()
    pet.mascot.x = pet.bounds.min_x + 100
    pet.mascot.start_action("walk", interrupt=False)
    calls["n"] = 0
    for _ in range(60):
        QTest.qWait(16)
    walk_calls = calls["n"]
    print(f"[2] walk 1s set_frame {walk_calls} 次（期望 ≥50）")
    assert walk_calls >= 50, walk_calls
    print("ROUND23 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
