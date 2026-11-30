# DPI-aware 精细轨迹：每 100ms 记录 SunAwtWindow 物理矩形，输出 CSV（与 verify_fix.analyze_track 对齐）
import ctypes
import sys
import time
from ctypes import wintypes
from pathlib import Path

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

user32 = ctypes.windll.user32
EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)


def find_mascot():
    found = []

    def cb(hwnd, lp):
        cbuf = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(hwnd, cbuf, 256)
        if cbuf.value == "SunAwtWindow":
            r = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(r))
            found.append((hwnd, r.left, r.top, r.right, r.bottom))
        return True

    user32.EnumWindows(EnumProc(cb), 0)
    return found[0] if found else None


out = sys.argv[1] if len(sys.argv) > 1 else str(Path(__file__).resolve().parent.parent / "output" / "_track_dpi.csv")
duration = float(sys.argv[2]) if len(sys.argv) > 2 else 120.0
t0 = time.time()
with open(out, "w", encoding="utf-8") as f:
    f.write("t,hwnd,l,t,r,b\n")
    while time.time() - t0 < duration:
        m = find_mascot()
        now = time.time() - t0
        if m:
            f.write(f"{now:.3f},{m[0]},{m[1]},{m[2]},{m[3]},{m[4]}\n")
        else:
            f.write(f"{now:.3f},NA,,,,\n")
        f.flush()
        time.sleep(0.1)
print("done", out)
