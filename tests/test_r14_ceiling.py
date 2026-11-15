"""第14轮验证：天花板倒挂（真实屏幕）——窗口负 y 仍完整渲染（旧引擎缺陷修复证明）。

关键断言：
1. hang 时窗口物理 top < 0（负 y 定位成立）；
2. 负 y 窗口的**可见部分**截图差分 > 阈值（内容真实渲染——旧引擎在此全透明）；
3. 可见区顶部有猫爪像素（顶部对齐正确）；
4. 挂 1~3s 后自动坠落回地面。
"""
import ctypes
import ctypes.wintypes as wt
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PIL import Image, ImageChops
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp


def find_window_rect(title: str) -> tuple[int, int, int, int] | None:
    result: list[tuple[int, int, int, int]] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _lp):
        buf = ctypes.create_unicode_buffer(64)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, 64)
        if buf.value == title and ctypes.windll.user32.IsWindowVisible(hwnd):
            r = wt.RECT()
            ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r))
            result.append((r.left, r.top, r.right, r.bottom))
        return True

    ctypes.windll.user32.EnumWindows(cb, 0)
    return result[0] if result else None


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=True)
    QTest.qWait(300)

    # 直达天花板（测试捷径：绕过 35s 爬墙）
    pet.scheduler.clear()
    pet.mascot.end_action()
    pet.mascot.x = (pet.bounds.min_x + pet.bounds.max_x) / 2
    pet._start_hang()
    QTest.qWait(300)

    assert pet.mascot.action_id == "hang"
    rect = find_window_rect("DesktopPet")
    assert rect is not None
    l, t, r, b = rect
    print(f"[1] hang 窗口物理矩形: ({l},{t})-({r},{b}) → top {t} {'< 0 ✓' if t < 0 else '≥0 ✗'}")
    assert t < 0, f"窗口应伸到屏幕上方（负 y），实际 top={t}"

    # 可见部分渲染差分（显示 vs 隐藏）
    vis_top = 0  # 屏幕内起始
    region = (l, vis_top, r, b)
    before = ImageGrab_compat(region)
    pet.window.hide()
    app.processEvents()
    time.sleep(0.15)
    after = ImageGrab_compat(region)
    pet.window.show()
    app.processEvents()
    diff = ImageChops.difference(before, after).getbbox()
    diff_px = 0 if diff is None else (diff[2] - diff[0]) * (diff[3] - diff[1])
    print(f"[2] 可见区差分 bbox={diff} → 像素量 {diff_px}")
    assert diff_px > 400, "负 y 窗口可见部分应渲染猫（旧引擎此处全透明）"

    # 顶部有猫爪内容（可见区前 60 行内存在非背景差分）
    top_strip = (l, 0, r, 60)
    b1 = ImageGrab_compat(top_strip)
    pet.window.hide()
    app.processEvents()
    time.sleep(0.15)
    b2 = ImageGrab_compat(top_strip)
    pet.window.show()
    app.processEvents()
    d2 = ImageChops.difference(b1, b2).getbbox()
    print(f"[3] 顶部 60px 条带差分 bbox={d2}")
    assert d2 is not None, "天花板附近应有猫爪内容"

    # 4) 挂 1~3s 后坠落
    t0 = time.monotonic()
    while pet.mascot.action_id == "hang" and time.monotonic() - t0 < 5:
        QTest.qWait(50)
    assert pet.mascot.action_id == "fall", pet.mascot.action_id
    print(f"[4] 挂 {time.monotonic() - t0:.1f}s 后自动坠落 ✓")
    QTest.qWait(2500)
    y, x = pet.mascot.y, pet.mascot.x
    ground = pet.screens.ground_for_x(x)
    on_platform = any(p.contains(x) and abs(p.y - y) < 1e-6 for p in pet._platforms)
    assert abs(y - ground) < 1e-6 or on_platform, (y, ground, len(pet._platforms))
    print(f"[4] 落回支撑面 OK（y={y:.0f}，地面 {ground:.0f}，平台承接={on_platform}）")

    print("ROUND14 TEST PASS")
    return 0


def ImageGrab_compat(bbox):
    from PIL import ImageGrab
    return ImageGrab.grab(bbox=bbox, all_screens=True)


if __name__ == "__main__":
    sys.exit(main())
