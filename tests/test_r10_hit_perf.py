"""第10轮验证：M1 验收——OS 层合成点击探针（点击穿透/alpha 命中）+ 性能预算初测。

A) 真实屏幕（非 offscreen）：
   - 探针窗垫在猫窗口透明余量下方 → 合成点击透明区 → 探针应收到（穿透✓），猫不进入 drag；
   - 合成点击猫身（alpha>0）→ OS 层命中 → 猫进入 drag（"合成点击能抓到猫"验收✓）。
B) offscreen：5s walk 重绘负载下 CPU%（process_time/墙钟）+ 内存（GetProcessMemoryInfo）。
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import time
from pathlib import Path

from PyQt6.QtWidgets import QWidget

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

# -- OS 层点击探针（真实屏幕） ------------------------------------------------


def _dpi_aware() -> None:
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:  # noqa: BLE001
        ctypes.windll.user32.SetProcessDPIAware()


def send_click(x: int, y: int) -> None:
    """真实 OS 级点击（SetCursorPos + mouse_event，绝对屏幕物理像素）。"""
    send_down(x, y)
    send_up()


def send_down(x: int, y: int) -> None:
    _dpi_aware()
    ctypes.windll.user32.SetCursorPos(int(x), int(y))
    time.sleep(0.05)
    ctypes.windll.user32.mouse_event(0x0002, 0, 0, 0, 0)  # LEFTDOWN
    time.sleep(0.05)


def send_up() -> None:
    ctypes.windll.user32.mouse_event(0x0004, 0, 0, 0, 0)  # LEFTUP
    time.sleep(0.05)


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


class ProbeWidget(QWidget):
    """点击探针：PyQt 陷阱——实例属性赋值不能覆盖 C++ 虚函数分发，必须子类重写。"""

    def __init__(self) -> None:
        super().__init__()
        self.hit = False

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.hit = True
        super().mousePressEvent(event)


def test_os_level_clicks() -> None:
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication
    from PyQt6.QtTest import QTest

    from pet.app import PetApp

    app = QApplication.instance() or QApplication(sys.argv)

    # 确定性 z 序（r10 审核修正）：探针先显示且带 StaysOnTop，猫后显示 →
    # 猫（同级别后显示）永远在探针之上；透明区点击才可能落到探针。
    probe = ProbeWidget()
    probe.setWindowFlag(Qt.WindowType.FramelessWindowHint)
    probe.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
    probe.setStyleSheet("background: magenta;")
    probe.resize(80, 80)
    probe.show()
    QTest.qWait(200)

    pet = PetApp(app, show=True)
    QTest.qWait(300)
    # 固定猫为站立（调度器会自主走路 → 窗口移动 → 点击坐标竞态；r11 教训）
    pet.scheduler.clear()
    pet.mascot.end_action()
    assert pet.mascot.start_action("idle", interrupt=False)
    QTest.qWait(150)
    rect = find_window_rect("DesktopPet")
    assert rect is not None, "找不到猫窗口"
    wl, wt_, wr, wb = rect
    dpr = app.primaryScreen().devicePixelRatio()

    # 探针移到猫窗口左余量区（透明列）下方
    # 注意坐标体系：wl/wt_ 是物理像素（GetWindowRect），Qt move/resize 吃逻辑像素 → 除以 dpr
    probe_x = round((wl - 40) / dpr)      # 覆盖左余量中心（物理 -40px → 逻辑）
    probe_y = round(((wt_ + wb) // 2 - 40) / dpr)
    probe.move(probe_x, probe_y)
    QTest.qWait(200)

    # A1) 点击猫窗口左侧透明余量。真屏 z 序解耦（R30 收尾轮）：
    # 探针与猫同为 StaysOnTop，用 raise_() 显式排层——A1 前探针到顶（盖过 Chrome 等
    # 普通窗口），A2 前猫窗回顶（盖过探针）→ 与桌面环境无关的确定性点击路由。
    margin_x = wl + 8
    margin_y = (wt_ + wb) // 2
    probe.raise_()
    QTest.qWait(150)
    send_click(margin_x, margin_y)
    QTest.qWait(150)
    print(f"[A1] 点击透明余量({margin_x},{margin_y}) → 探针={probe.hit}, 猫={pet.mascot.action_id}")
    assert probe.hit, "透明区点击应穿透到探针"
    assert pet.mascot.action_id != "drag", "透明区点击不应抓到猫"

    # A2) 点击猫身（画布中心附近）：猫窗回顶（盖过探针）→ DOWN=drag → UP=land
    pet.window.raise_()
    QTest.qWait(150)
    body_x = (wl + wr) // 2
    body_y = (wt_ + wb) // 2
    send_down(body_x, body_y)
    QTest.qWait(80)
    # 拖出半径 → 拎起（R28：按住+位移≥60px 才算拎起，按住轻揉=抚摸）
    import ctypes as _ct
    _ct.windll.user32.SetCursorPos(body_x + 80, body_y + 80)
    time.sleep(0.08)
    QTest.qWait(120)
    print(f"[A2a] 按住猫身({body_x},{body_y})+拖出半径 → 猫动作={pet.mascot.action_id}")
    assert pet.mascot.action_id == "drag", f"OS 层点击应抓到猫，实际 {pet.mascot.action_id}"
    send_up()
    QTest.qWait(200)
    print(f"[A2b] 松手 → 猫动作={pet.mascot.action_id}")
    assert pet.mascot.action_id in ("land", "idle", "walk", "sit")
    probe.close()
    print("[A] OS 层点击探针 PASS（穿透 + alpha 命中）")


def test_perf_budget() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication

    import random as _random
    from pet.app import PetApp
    from pet.scheduler import DEFAULT_POOL, IdleScheduler, PoolEntry

    pool = {"walk": PoolEntry(weight=1.0, min_ms=6000, max_ms=6000)}  # 持续重绘负载
    app = QApplication.instance() or QApplication(sys.argv)
    pet = PetApp(app, show=False,
                 scheduler=IdleScheduler(pool=pool, rng=_random.Random(2)))

    class MemInfo(ctypes.Structure):
        _fields_ = [
            ("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
            ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
            ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
            ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
            ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t),
        ]

    def working_set_mb() -> float:
        mi = MemInfo()
        mi.cb = ctypes.sizeof(MemInfo)
        ctypes.windll.psapi.GetProcessMemoryInfo(
            ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(mi), ctypes.sizeof(mi))
        return mi.WorkingSetSize / (1024 * 1024)

    # 5s 持续 walk（offscreen 重绘路径）
    cpu_t0 = time.process_time()
    wall_t0 = time.perf_counter()
    for _ in range(300):
        QTest.qWait(16)
    cpu_dt = time.process_time() - cpu_t0
    wall_dt = time.perf_counter() - wall_t0
    cpu_pct = cpu_dt / wall_dt * 100
    mem_mb = working_set_mb()
    print(f"[B] 5s walk: CPU {cpu_pct:.1f}%（process_time/墙钟, offscreen 含软件渲染）, "
          f"内存 {mem_mb:.1f} MB")
    # 预算（设计 §2）：内存 <80MB 告警线 / CPU 真实屏幕另测（offscreen 软渲染偏高，放 40%）
    assert mem_mb < 120, f"内存超预算: {mem_mb:.1f}MB"
    assert cpu_pct < 40, f"offscreen CPU 超预算: {cpu_pct:.1f}%"


def main() -> int:
    if os.environ.get("QT_QPA_PLATFORM") == "offscreen":
        print("skip OS 探针（offscreen）")
        test_perf_budget()
    else:
        test_os_level_clicks()
        test_perf_budget()
    print("ROUND10 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
