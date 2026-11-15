"""第2轮验证：透明置顶窗口真实上屏（窗口矩形/DPI/渲染内容）。

流程：创建 Qt 事件循环 → 显示窗口（站立帧，任务栏上方居中）→
EnumWindows 轮询找到窗口 → 校验物理矩形与位置 → 前后截图差分证明猫已渲染 → 自动退出。
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ctypes
import ctypes.wintypes as wt

from PIL import ImageGrab
from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from pet.assets import GROUND_Y, load_library
from pet.window import WINDOW_SIZE, PetWindow, window_pos_for

DPI_AWARE = ctypes.windll.user32.SetProcessDpiAwarenessContext
try:
    DPI_AWARE(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2（截图/矩形用物理坐标）
except Exception:  # noqa: BLE001 — 旧系统回退
    ctypes.windll.user32.SetProcessDPIAware()


def find_window_rect(title: str) -> tuple[int, int, int, int] | None:
    """EnumWindows 按标题找可见窗口，返回物理矩形 (l, t, r, b)。"""
    result: list[tuple[int, int, int, int]] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _lparam):
        buf = ctypes.create_unicode_buffer(64)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, 64)
        if buf.value == title and ctypes.windll.user32.IsWindowVisible(hwnd):
            rect = wt.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect))
            result.append((rect.left, rect.top, rect.right, rect.bottom))
        return True

    ctypes.windll.user32.EnumWindows(cb, 0)
    return result[0] if result else None


def main() -> int:
    app = QApplication(sys.argv)
    lib = load_library()
    idle_frame = lib.action_frames("idle")[0]

    screen = app.primaryScreen().availableGeometry()
    cat_x = screen.center().x()
    cat_y = screen.bottom()  # 任务栏上缘（availableGeometry 底=工作区底）
    expected_logical = window_pos_for(cat_x, cat_y)

    win = PetWindow()
    win.set_frame(idle_frame)
    win.set_cat_pos(float(cat_x), float(cat_y))
    win.show()

    report: dict = {}

    def check() -> None:
        rect = find_window_rect("DesktopPet")
        report["rect"] = rect
        if rect is None:
            report["ok"] = False
            QTimer.singleShot(0, app.quit)
            return
        l, t, r, b = rect
        w, h = r - l, b - t
        dpr = app.primaryScreen().devicePixelRatio()
        report["physical_size"] = (w, h)
        report["dpr"] = dpr
        exp_phys = round(WINDOW_SIZE * dpr)
        report["expected_physical"] = exp_phys
        report["pos_match"] = (
            abs(l - round(expected_logical[0] * dpr)) <= 2
            and abs(t - round(expected_logical[1] * dpr)) <= 2
        )
        # 截图差分：显示 vs 隐藏，区域中心非零差分 = 猫已真实渲染
        region = (l, t, r, b)
        before = ImageGrab.grab(bbox=region, all_screens=True)
        win.hide()
        app.processEvents()
        time.sleep(0.15)
        after = ImageGrab.grab(bbox=region, all_screens=True)
        diff = sum(
            1
            for p1, p2 in zip(before.getdata(), after.getdata())
            if p1 != p2
        )
        report["diff_pixels"] = diff
        report["ok"] = (
            abs(w - exp_phys) <= 2
            and abs(h - exp_phys) <= 2
            and report["pos_match"]
            and diff > 500
        )
        QTimer.singleShot(0, app.quit)

    QTimer.singleShot(400, check)  # 等窗口实际显示
    app.exec()

    print("rect(physical):", report.get("rect"))
    print("dpr:", report.get("dpr"), "size:", report.get("physical_size"),
          "expected:", report.get("expected_physical"))
    print("pos_match:", report.get("pos_match"))
    print("diff_pixels:", report.get("diff_pixels"))
    if report.get("ok"):
        print("ROUND2 TEST PASS")
        return 0
    print("ROUND2 TEST FAIL")
    return 1


if __name__ == "__main__":
    sys.exit(main())
