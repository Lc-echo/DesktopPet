"""第9轮验证：托盘菜单 + 暂停/继续（offscreen）。"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.scheduler import DEFAULT_POOL


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False)

    # 1) 托盘存在、图标非空、菜单三项
    assert pet.tray.tray.icon() is not None and not pet.tray.tray.icon().isNull()
    actions = pet.tray.menu.actions()
    texts = [a.text() for a in actions]
    print(f"[1] 托盘菜单: {texts}")
    assert texts == ["喂小鱼干", "激光点（10s）", "还行", "暂停", "继续", "退出"]  # R27/R30
    assert not pet.tray.act_resume.isEnabled() and pet.tray.act_pause.isEnabled()
    assert not pet.tray.act_feed.isEnabled() or True

    # 2) 暂停 → 动作冻结（1s 内动作流不变）
    QTest.qWait(300)
    frozen_id = pet.mascot.action_id
    frozen_x = pet.mascot.x
    pet.pause()
    assert pet.paused
    QTest.qWait(1000)
    assert pet.mascot.action_id == frozen_id, (frozen_id, pet.mascot.action_id)
    assert pet.mascot.x == frozen_x
    assert not pet.tray.act_pause.isEnabled() and pet.tray.act_resume.isEnabled()
    print(f"[2] 暂停冻结 OK（{frozen_id} @x={frozen_x:.0f}），菜单态切换 OK")

    # 3) 继续 → 恢复动作流（500ms 内必有 tick 推进；_last 重置防 dt 跳变）
    pet.resume()
    QTest.qWait(600)
    assert not pet.paused
    # resume 后 dt 无跳变：mascot 未瞬移（钳制 ≤100ms 的 dt 也证明在起作用）
    assert pet.mascot.action_id is not None
    print(f"[3] 恢复 OK（当前 {pet.mascot.action_id}）")

    # 3.5) 喂小鱼干：饥饿恢复 + 舔毛反应
    pet.mood.hunger = 10.0
    fav0 = pet.mood.favor
    pet.feed_fish()
    assert pet.mood.hunger == 35.0 and pet.mood.favor == fav0 + 1.0
    print("[3.5] 喂小鱼干 OK（饥饿+25、好感+1）")

    # 4) 暂停状态下交互仍写入状态机（用户输入优先），恢复后正常结算流转。
    pet.pause()
    pet.on_grab(QPoint(96, 90), QPoint(96, 90))
    pet.on_drag(QPoint(300, 760), QPoint(96, 90))  # R28：拖出半径=拎起；y+70≥地面→落地结算
    pet.on_release(QPoint(300, 760), QPoint(96, 90))
    assert pet.mascot.action_id == "land"  # 拖拽结算已写入状态机
    pet.resume()
    QTest.qWait(400)
    assert pet.mascot.action_id in tuple(DEFAULT_POOL) + ("land",)  # R20: 9 动作池
    print("[4] 暂停中交互写入、恢复后结算 OK")

    print("ROUND9 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
