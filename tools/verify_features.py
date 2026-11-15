"""功能包验证：轮询 javaw 窗口并截图，报告静止段与画面变化（DPI aware）。
用法: python tools/verify_features.py <秒数> <输出目录>
"""
import ctypes
import ctypes.wintypes as wt
import time
import sys
import os

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

from PIL import ImageGrab

DUR = int(sys.argv[1])
OUT = sys.argv[2]
os.makedirs(OUT, exist_ok=True)

user32 = ctypes.windll.user32


def find_windows():
    pids = set()
    import subprocess
    for img_name in ("DesktopPet.exe", "javaw.exe"):
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {img_name}", "/FO", "CSV"],
                             capture_output=True).stdout.decode("gbk", errors="replace")
        for line in out.splitlines():
            if line.startswith(f'"{img_name}"'):
                pids.add(int(line.split('","')[1]))
    res = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(h):
            r = wt.RECT()
            user32.GetWindowRect(h, ctypes.byref(r))
            w, hgt = r.right - r.left, r.bottom - r.top
            if 0 < w < 300 and 0 < hgt < 300:
                res.append((h, r.left, r.top, w, hgt))
        return True

    user32.EnumWindows(cb, 0)
    return res


def sig(im):
    g = im.convert("L").resize((24, 24))
    return list(g.getdata())


t0 = time.time()
last_sig, last_pos, shots = None, None, 0
states = []  # (time, sig, path)
while time.time() - t0 < DUR:
    ws = find_windows()
    if ws:
        h, x, y, w, hgt = ws[0]
        im = ImageGrab.grab(bbox=(x, y, x + w, y + hgt))
        s = sig(im)
        moved = last_pos is not None and (abs(x - last_pos[0]) + abs(y - last_pos[1])) > 3
        changed = last_sig is not None and sum(abs(a - b) for a, b in zip(s, last_sig)) > 40
        path = os.path.join(OUT, f"{time.time()-t0:06.1f}_x{x}_y{y}_{'M' if moved else 'S'}.png")
        im.save(path)
        states.append((round(time.time() - t0, 1), x, y, moved, changed, path))
        last_sig, last_pos = s, (x, y)
    time.sleep(1.0)

print(f"shots={len(states)}")
# 归并连续相同画面段
segs = []
for t, x, y, moved, changed, path in states:
    key = (x // 8, y // 8, not moved)
    if segs and segs[-1]["key"] == key and not changed:
        segs[-1]["end"] = t
        segs[-1]["paths"].append(path)
    else:
        segs.append({"key": key, "start": t, "end": t, "moved": moved, "paths": [path]})
for sg in segs:
    span = sg["end"] - sg["start"]
    if span >= 2 or sg["moved"]:
        print(f"{sg['start']:6.1f}-{sg['end']:6.1f}s {'MOVE' if sg['moved'] else 'STILL'} n={len(sg['paths'])} ex={os.path.basename(sg['paths'][0])}")
print("ALL-PATHS", OUT)
