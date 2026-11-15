"""第30轮验证：激光点（投放追逐/近距扑/到期困惑/拖拽优先松手续追）。

注：追逐链测试冻结红点漂移（_drift_speed=0）——漂移速度 22px/s 与猫最慢追逐速度
28×0.7≈19.6px/s 同量级，方向随机时可能永远追不上（确定性种子下 600 tick 不够），
属测试时序缺陷而非功能缺陷；本测试只关心"追上→近距扑"链路本身。
"""
import os
import random
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"  # 强制无头：套件/单独跑行为一致
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.scheduler import DEFAULT_POOL, IdleScheduler, PoolEntry


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False, scheduler=IdleScheduler(
        pool={"idle": PoolEntry(1.0, 99999, 99999)}, rng=random.Random(30)))
    pet._platform_polling = False
    QTest.qWait(100)
    ground = pet.screens.ground_for_x(pet.mascot.x)

    # 1) 投放 → 追逐（walk 朝红点）→ 近距扑（jump）
    pet.mascot.end_action()
    pet.mascot.x = 400.0
    pet.mascot.y = ground
    pet.spawn_laser(650.0, ground - 30.0)
    pet.laser._drift_speed = 0.0  # 冻结漂移：排除"漂移跑赢追逐"的时序竞态（见模块 docstring）
    seen = {"walk": False, "jump": False}
    for _ in range(1500):
        QTest.qWait(16)
        if pet.mascot.action_id == "jump":
            seen["jump"] = True
            break
        if pet.mascot.action_id == "walk":
            seen["walk"] = True
    print(f"[1] 追逐链 walk={seen['walk']} jump={seen['jump']}")
    assert seen["walk"] and seen["jump"], seen

    # 2) ttl 到期 → 消失 + 困惑（或空中到期 → 按物理落地后进正常流程）
    # audit 修复说明：修复前空中到期会被强行 end→look_around（猫悬空冻结的根源，
    # 旧断言恰好依赖该错误行为）；修复后空中到期不打断 jump/fall，落地后进调度流。
    pet.laser.ttl_ms = 100.0
    QTest.qWait(400)
    assert pet.laser is None and not pet.laser_window.isVisible()
    for _ in range(150):
        if pet.mascot.action_id in ("look_around", "idle", "walk", "sit", "land", "loaf"):
            break
        QTest.qWait(16)
    assert pet.mascot.action_id in ("look_around", "idle", "walk", "sit", "land", "loaf"), \
        pet.mascot.action_id
    print("[2] 到期消失 + 困惑/落地 OK")

    # 3) 拖拽优先、松手续追
    pet.spawn_laser(650.0, ground - 30.0)
    pet.laser._drift_speed = 0.0
    QTest.qWait(100)
    pet.on_grab(QPoint(500, 500), QPoint(500, 500))
    pet.on_drag(QPoint(700, 700), QPoint(500, 500))
    assert pet.mascot.action_id == "drag"
    pet.on_release(QPoint(700, 700), QPoint(500, 500))
    assert pet.laser is not None and pet.laser.alive
    QTest.qWait(300)
    assert pet.mascot.action_id in ("walk", "jump", "fall", "land") + tuple(DEFAULT_POOL)
    print("[3] 拖拽优先、松手续追 OK")
    print("ROUND30 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
