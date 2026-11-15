import ctypes
import ctypes.wintypes as wt
import time
import sys

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    pass

user32 = ctypes.windll.user32
TARGET = int(sys.argv[1])
DUR = int(sys.argv[2])
SCREEN_W = user32.GetSystemMetrics(0)
SCREEN_H = user32.GetSystemMetrics(1)


def find_windows():
    res = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def cb(h, l):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
        if pid.value == TARGET and user32.IsWindowVisible(h):
            r = wt.RECT()
            user32.GetWindowRect(h, ctypes.byref(r))
            w, hgt = r.right - r.left, r.bottom - r.top
            if 0 < w < 300 and 0 < hgt < 300:
                res.append((r.left, r.top, w, hgt))
        return True

    user32.EnumWindows(cb, 0)
    return res


t0 = time.time()
last = None
climb_events = []
while time.time() - t0 < DUR:
    ws = find_windows()
    if ws:
        x, y, w, h = ws[0]
        tag = ''
        if last:
            dx, dy = x - last[0], y - last[1]
            at_left = x <= 8
            at_right = x + w >= SCREEN_W - 8
            if dy <= -3 and (at_left or at_right):
                tag = 'CLIMB'
                climb_events.append((round(time.time() - t0, 1), x, y, dx, dy, 'L' if at_left else 'R'))
            elif abs(dx) >= 3 and at_left:
                tag = 'AT-L'
            elif abs(dx) >= 3 and at_right:
                tag = 'AT-R'
        print(f'{time.time()-t0:6.1f}s x={x:5d} y={y:5d} w={w:4d} h={h:4d} {tag}', flush=True)
        last = (x, y)
    else:
        print(f'{time.time()-t0:6.1f}s no-window', flush=True)
        last = None
    time.sleep(0.5)

print('==== SUMMARY ====')
print('screen:', SCREEN_W, 'x', SCREEN_H)
print('climb events:', len(climb_events))
for e in climb_events:
    print(e)
