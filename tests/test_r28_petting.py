"""第28轮验证：抚摸手势（半径内轻揉=涨好感不跟手；拖出=拎起；原地点按不打断）。

附：喂食托管回归（2026-11-14 审查修复轮）——feed_fish 的 groom 必须 note 进调度，
否则 loop:true 的舔毛永不到期（同日"喂食后无限舔毛"bug 的回归断言）。
"""
import os
import random
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PET_RADIUS, PetApp
from pet.scheduler import DEFAULT_POOL, IdleScheduler, PoolEntry


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False, scheduler=IdleScheduler(
        pool={"idle": PoolEntry(1.0, 99999, 99999)}, rng=random.Random(28)))
    pet._platform_polling = False
    QTest.qWait(150)

    # 1) 半径内轻揉 → 抚摸（不跟手、涨好感、动作不被打断）
    pet.scheduler.clear()
    pet.mascot.end_action()
    pet.mascot.start_action("idle", interrupt=False)
    fav0 = pet.mood.favor
    origin = QPoint(1000, 900)
    pet.on_grab(origin, origin)
    for dx in range(0, 50, 10):
        pet.on_drag(QPoint(1000 + dx, 900), origin)
        QTest.qWait(16)
    assert not pet._drag_mode, "半径内不应进入拎起"
    assert pet.mascot.action_id == "idle", pet.mascot.action_id
    assert pet.mood.favor > fav0, "抚摸应涨好感"
    print(f"[1] 抚摸：好感 {fav0}→{pet.mood.favor}，猫保持 idle 不跟手")

    # 2) 拖出半径 → 拎起跟手（拎起一次 annoy 一次：好感应下降）
    fav1 = pet.mood.favor
    pet.on_drag(QPoint(int(1000 + PET_RADIUS + 40), 900), origin)
    assert pet._drag_mode and pet.mascot.action_id == "drag"
    assert pet.mood.favor < fav1, "拎起应扣好感（annoy 接线回归）"
    print(f"[2] 拖出半径 → 拎起跟手 OK，好感 {fav1}→{pet.mood.favor}")

    # 3) 松手 → 结算
    pet.on_release(QPoint(1100, 900), origin)
    assert pet.mascot.action_id in tuple(DEFAULT_POOL) + ("land", "fall")
    print("[3] 松手结算 OK")

    # 4) 原地点按（无位移松手）→ 猫不受影响
    pet.mascot.end_action()
    pet.mascot.start_action("sit", interrupt=False)
    act0 = pet.mascot.action_id
    pet.on_grab(QPoint(96, 90), QPoint(96, 90))
    pet.on_release(QPoint(96, 90), QPoint(96, 90))
    assert pet.mascot.action_id == act0
    print("[4] 原地点按不打断 OK")

    # 5) 喂食 → groom 必须受托管且可到期（回归：clear 后漏 note → 无限舔毛）
    pet.feed_fish()
    assert pet.mascot.action_id == "groom", pet.mascot.action_id
    assert pet.scheduler.managed("groom"), \
        "喂食舔毛必须受托管（scheduler.note 缺失 = loop:true 永不到期）"
    pet.scheduler.tick(pet.scheduler._remaining_ms + 1)
    assert pet.scheduler.expired(), "托管时长拨快后应到期"
    pet.mascot.end_action()
    print("[5] 喂食 → groom 受托管且可到期 OK")
    print("ROUND28 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
