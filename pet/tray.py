"""托盘菜单：暂停/继续、退出（R9）。

图标用 shime1 缩小生成（离线、零素材依赖）；暂停=主循环冻结（timer 保持、不重绘），
继续=解冻并重置 _last 防时间跳变。
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image
from PyQt6.QtCore import QObject
from PyQt6.QtGui import QAction, QIcon, QImage, QPixmap
from PyQt6.QtWidgets import QMenu, QSystemTrayIcon

from pet.assets import CANVAS
from pet.props import LASER_TTL_MS

#: 应用图标（透明化重制的像素猫窗图标；缺失时回退由站立帧生成）
ICON_PATH = Path(__file__).resolve().parent / "icon.png"


def make_tray_icon(frame: Image.Image | None = None) -> QIcon:
    """应用图标 → 托盘图标（64px）。优先 pet/icon.png，缺失时回退由帧生成。"""
    if ICON_PATH.is_file():
        source = Image.open(ICON_PATH)
    else:
        assert frame is not None, "缺少图标文件时必须提供帧"
        bbox = frame.getchannel("A").getbbox() or (0, 0, CANVAS, CANVAS)
        source = frame.crop(bbox)
    source.thumbnail((64, 64), Image.NEAREST)
    rgba = source.convert("RGBA")
    raw = rgba.tobytes("raw", "RGBA")
    img = QImage(raw, rgba.width, rgba.height, 4 * rgba.width,
                 QImage.Format.Format_RGBA8888)
    return QIcon(QPixmap.fromImage(img))


class TrayController(QObject):
    """托盘入口。pause/resume/quit/feed 回调由 app 注入（R27 增喂食与 mood 标签）。"""

    def __init__(self, icon: QIcon, *, pause_cb, resume_cb, quit_cb,
                 feed_cb=None, laser_cb=None) -> None:
        super().__init__()
        self.tray = QSystemTrayIcon(icon)
        self.menu = QMenu()
        self.act_feed = QAction("喂小鱼干")
        if feed_cb is not None:
            self.act_feed.triggered.connect(feed_cb)
        else:
            self.act_feed.setEnabled(False)
        self.act_laser = QAction(f"激光点（{int(LASER_TTL_MS / 1000)}s）")
        if laser_cb is not None:
            self.act_laser.triggered.connect(laser_cb)
        else:
            self.act_laser.setEnabled(False)
        self.act_mood = QAction("还行")
        self.act_mood.setEnabled(False)  # 环境式表达（迭代 28 轮）：只读单行
        self.act_pause = QAction("暂停")
        self.act_pause.triggered.connect(pause_cb)
        self.act_resume = QAction("继续")
        self.act_resume.triggered.connect(resume_cb)
        self.act_resume.setEnabled(False)
        self.act_quit = QAction("退出")
        self.act_quit.triggered.connect(quit_cb)
        for a in (self.act_feed, self.act_laser, self.act_mood, self.act_pause,
                  self.act_resume, self.act_quit):
            self.menu.addAction(a)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip("DesktopPet")

    def show(self) -> None:
        self.tray.show()

    def set_paused(self, paused: bool) -> None:
        self.act_pause.setEnabled(not paused)
        self.act_resume.setEnabled(paused)
        self.tray.setToolTip("DesktopPet（已暂停）" if paused else "DesktopPet")

    def set_mood_tag(self, tag: str) -> None:
        """mood 单行文字（迭代 28 轮：禁 HUD，环境式表达）。"""
        self.act_mood.setText(tag)
