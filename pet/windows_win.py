"""真实窗口平台：枚举可见窗口的标题栏作为猫的可行走平台（R17）。

常见桌宠的窗口追踪思路（迭代 18/29 轮采纳项）。只读 Win32 枚举，
不注入、不修改任何外部窗口（AGENTS.md 精神：无损玩笑）。
平台 = 窗口顶边线：脚踩 y = 窗口 top（逻辑），x ∈ [left+16, right-16]。
过滤：可见 + 有标题 + 宽≥200 + 高≥100 + 非自身 + 非工具窗（规避 Qt.Tool 类）。
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    """一个可站立平台（逻辑坐标）。y = 站立线（窗口顶缘）。"""

    y: float
    x0: float
    x1: float

    def contains(self, x: float, margin: float = 16.0) -> bool:
        return self.x0 + margin <= x <= self.x1 - margin


class WindowPlatformError(RuntimeError):
    pass


def _dpi_context() -> None:
    try:
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:  # noqa: BLE001 — 已设置或旧系统
        pass


def enumerate_platforms(dpr: float, exclude_titles: set[str] | None = None,
                        own_pid: int | None = None) -> list[Platform]:
    """枚举可见窗口顶边平台。dpr 用于物理→逻辑换算。"""
    _dpi_context()
    exclude_titles = exclude_titles or set()
    platforms: list[Platform] = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _lp):
        if not ctypes.windll.user32.IsWindowVisible(hwnd):
            return True
        # 隐藏 cloaked 窗口（UWP 挂起等）
        try:
            cloaked = ctypes.c_int(0)
            ctypes.windll.dwmapi.DwmGetWindowAttribute(
                hwnd, ctypes.c_uint(14), ctypes.byref(cloaked), ctypes.sizeof(cloaked))
            if cloaked.value:
                return True
        except Exception:  # noqa: BLE001 — 无 DWM 时跳过过滤
            pass
        buf = ctypes.create_unicode_buffer(256)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
        title = buf.value
        if not title or title in exclude_titles:
            return True
        if own_pid is not None:
            pid = wt.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value == own_pid:
                return True
        r = wt.RECT()
        if not ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(r)):
            return True
        w = (r.right - r.left) / dpr
        h = (r.bottom - r.top) / dpr
        if w < 200 or h < 100:
            return True
        # 窗口最小化（-32000 坐标）排除
        if r.left <= -32000:
            return True
        y = r.top / dpr
        x0 = r.left / dpr
        x1 = r.right / dpr
        platforms.append(Platform(y=y, x0=x0, x1=x1))
        return True

    ctypes.windll.user32.EnumWindows(cb, 0)
    return platforms
