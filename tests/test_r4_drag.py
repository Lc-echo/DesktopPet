"""第4轮验证：拖拽闭环（Qt 合成鼠标事件 → drag 两相 → 松手 land → 回 idle）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QEvent, QPointF, QPoint, Qt
from PyQt6.QtGui import QMouseEvent
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import GRAB_OFFSET_DY, PetApp
from pet.scheduler import DEFAULT_POOL


def send_move(win, global_x: int, global_y: int) -> None:
    """注入带显式全局坐标的 move 事件（绕开 QTest 插值与窗口移动的反馈回路）。"""
    _send(win, QEvent.Type.MouseMove, global_x, global_y,
          Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)


def send_release(win, global_x: int, global_y: int) -> None:
    _send(win, QEvent.Type.MouseButtonRelease, global_x, global_y,
          Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)


def _send(win, ev_type, gx: int, gy: int, button, buttons) -> None:
    org = win.mapToGlobal(QPoint(0, 0))
    local = QPointF(gx - org.x(), gy - org.y())
    ev = QMouseEvent(
        ev_type, local, QPointF(gx, gy),
        button, buttons, Qt.KeyboardModifier.NoModifier,
    )
    getattr(win, {
        QEvent.Type.MouseMove: "mouseMoveEvent",
        QEvent.Type.MouseButtonRelease: "mouseReleaseEvent",
    }[ev_type])(ev)  # 直接派发给处理器（不经过队列，确定性）


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=True)

    QTest.qWait(60)  # 首个调度 tick（r7 起：初始动作由调度器驱动，不手工启动）
    assert pet.mascot.action_id in tuple(DEFAULT_POOL), pet.mascot.action_id  # R20

    # 1) 按住猫身（画布内 alpha>0 的点：窗口局部 (96, 90)）
    QTest.mousePress(pet.window, Qt.MouseButton.LeftButton, pos=QPoint(96, 90))
    QTest.qWait(50)
    # R28：按住需拖出 60px 半径才进入拎起（按住轻揉=抚摸）
    send_move(pet.window, 1400, 1500)
    QTest.qWait(50)
    assert pet.mascot.action_id == "drag", pet.mascot.action_id
    print("[1] 按住+拖出半径 → drag OK")

    # 2) 显式全局坐标拖拽两步：猫脚底 = 光标 + GRAB_OFFSET_DY
    for gx, gy in ((1100, 900), (1250, 1100)):
        send_move(pet.window, gx, gy)
        QTest.qWait(30)
        print(f"[2] 目标({gx},{gy}) → cat=({pet.mascot.x:.0f},{pet.mascot.y:.0f})")
        assert abs(pet.mascot.x - gx) <= 1
        assert abs(pet.mascot.y - (gy + GRAB_OFFSET_DY)) <= 1
    print("[2] 拖拽跟随（显式全局坐标）OK")

    # 3) 松手（光标在猫当前位置）→ 贴地 + land
    send_release(pet.window, int(pet.mascot.x), int(pet.mascot.y) - GRAB_OFFSET_DY)
    QTest.qWait(50)
    assert pet.mascot.action_id == "land", pet.mascot.action_id
    assert pet.mascot.y == pet.ground_y
    print("[3] 松手 → 贴地 + land OK")

    # 4) land 播完（260ms）后调度器接管（r7 起：抽签回 idle/walk/sit 之一）
    QTest.qWait(500)
    assert pet.mascot.action_id in tuple(DEFAULT_POOL), pet.mascot.action_id  # R20
    print(f"[4] land 播完 → 调度接管（{pet.mascot.action_id}）OK")

    # 5) walk 时拖拽可打断（P0 打断 P3；R28：需拖出抚摸半径）
    pet.mascot.start_action("walk")
    QTest.qWait(30)
    QTest.mousePress(pet.window, Qt.MouseButton.LeftButton, pos=QPoint(96, 90))
    QTest.qWait(30)
    send_move(pet.window, 1500, 1500)
    QTest.qWait(50)
    assert pet.mascot.action_id == "drag"
    send_release(pet.window, int(pet.mascot.x), int(pet.mascot.y) - GRAB_OFFSET_DY)
    QTest.qWait(300)
    print("[5] 拖拽打断走路 OK（P0 > P3）")

    QTest.qWait(300)
    print("ROUND4 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
