"""透明置顶桌宠窗口。

关键规范（来源：迭代 31/32 轮 + 设计 v2 §2）：
- `WA_TranslucentBackground` + `FramelessWindowHint`，attribute **必须在 show() 之前设置**
  （show 之后改 flag 要重建原生窗口）；
- Windows 上 Qt 透明背景内部即 layered window：per-pixel alpha、**全透明像素自动点击穿透**
  （像素级命中免费获得），无需每帧 setMask（1-bit 遮罩，慢且边缘生硬）；
- 窗口比画布大一圈（EFFECT_MARGIN），给特效（Zzz/问号/尾巴/挤压拉伸）留绘制余量；
- 猫物理坐标 (x, y) = **脚底中心**（屏幕全局逻辑坐标）；窗口跟随公式见 :func:`window_pos_for`。

坐标/DPI 约定：本模块全部使用 Qt **逻辑坐标**；DPI 缩放由 Qt 处理（128 逻辑 px = 192 物理 px @1.5x）。
"""
from __future__ import annotations

from typing import Callable

from PIL import Image
from PyQt6.QtCore import QPointF, QPoint, Qt
from PyQt6.QtGui import QColor, QImage, QPainter
from PyQt6.QtWidgets import QWidget

from pet.assets import CANVAS, Frame
from pet.render import SpriteTransform

#: 特效绘制余量（窗口四边各留这么多逻辑 px）
EFFECT_MARGIN = 32
#: 窗口逻辑尺寸（画布 + 四边余量）
WINDOW_SIZE = CANVAS + 2 * EFFECT_MARGIN  # 192
#: 帧画布在窗口内的左上角偏移
SPRITE_OFFSET = (EFFECT_MARGIN, EFFECT_MARGIN)  # (32, 32)


def window_pos_for(cat_x: float, cat_y: float) -> tuple[int, int]:
    """猫脚底中心 (x,y) → 窗口左上角逻辑坐标。

    帧画布底缘中点即脚底：画布顶=窗口顶+32，画布底=窗口顶+160=脚底 y。
    """
    return (round(cat_x - WINDOW_SIZE / 2), round(cat_y - CANVAS - EFFECT_MARGIN))


class _FrameCache:
    """PIL 帧 → QImage 的转换缓存（含缓冲区保活，防 QImage 底层 bytes 被 GC）。

    key 用 (帧名, 镜像) 而非 id(image)：id 在对象被 GC 后可能被新对象复用，
    会命中错误缓存帧（AssetLibrary 的帧名与图像一一对应，名字做 key 无此雷）。
    """

    def __init__(self) -> None:
        self._cache: dict[tuple[str, bool], tuple[QImage, bytes]] = {}

    def get(self, frame: Frame, mirrored: bool) -> QImage:
        key = (frame.name, mirrored)
        hit = self._cache.get(key)
        if hit is not None:
            return hit[0]
        image = frame.image
        src = image.transpose(Image.FLIP_LEFT_RIGHT) if mirrored else image
        rgba = src.convert("RGBA")
        raw = rgba.tobytes("raw", "RGBA")
        stride = 4 * CANVAS
        img = QImage(raw, CANVAS, CANVAS, stride, QImage.Format.Format_RGBA8888)
        if img.isNull():
            raise RuntimeError("QImage 构造失败")
        self._cache[key] = (img, raw)  # raw 与 img 绑定保活
        return img


class PetWindow(QWidget):
    """单只猫的透明置顶窗口。

    R4 起支持拖拽：鼠标事件经 OS 层 alpha 命中自然过滤（全透明像素收不到事件），
    controller 回调由 app 层注入（窗口不依赖状态机，保持单向依赖）。
    """

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        # 铁律（迭代31轮）：必须在 show() 之前设置，show 后改 attribute 不生效
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(WINDOW_SIZE, WINDOW_SIZE)
        self.setWindowTitle("DesktopPet")

        self._frame_cache = _FrameCache()
        self._pixmap: QImage | None = None
        self._mirrored = False
        self._transform: SpriteTransform | None = None
        self._cat_pos = (0.0, 0.0)  # 脚底中心（逻辑坐标）
        self._grab_active = False
        self._press_origin = None
        self.controller = None  # app 层注入：on_grab/on_drag(pos, origin)/on_release

    # -- 状态注入（R3 起由渲染循环调用） ----------------------------------

    def set_frame(self, frame: Frame, mirrored: bool = False,
                  transform: SpriteTransform | None = None) -> None:
        """更新当前帧（assets.Frame，128² RGBA）。镜像在缓存层完成，paintEvent 零开销。

        transform 非恒等时 paintEvent 走枢轴缩放路径（呼吸/squash）。
        """
        self._pixmap = self._frame_cache.get(frame, mirrored)
        self._mirrored = mirrored
        self._transform = transform
        self.update()

    def set_cat_pos(self, x: float, y: float) -> None:
        """移动猫（脚底中心）。窗口跟随。"""
        self._cat_pos = (x, y)
        wx, wy = window_pos_for(x, y)
        self.move(wx, wy)

    def cat_pos(self) -> tuple[float, float]:
        return self._cat_pos

    # -- 渲染 --------------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt 命名)
        if self._pixmap is None:
            return
        painter = QPainter(self)
        try:
            # FastTransformation（默认）= 最邻近：像素风保持锐利（设计 §2 渲染规格）
            t = self._transform
            if t is not None and (abs(t.sx - 1.0) > 1e-4 or abs(t.sy - 1.0) > 1e-4):
                # 枢轴缩放（脚底不悬浮）：先平移枢轴，缩放后向左上回退半画布
                painter.translate(QPointF(t.pivot_x, t.pivot_y))
                painter.scale(t.sx, t.sy)
                painter.drawImage(QPointF(-CANVAS / 2, -CANVAS), self._pixmap)
            else:
                painter.drawImage(QPoint(*SPRITE_OFFSET), self._pixmap)
        finally:
            painter.end()

    # -- 鼠标事件（R4 拖拽） ------------------------------------------------

    # （R30 激光点窗口见下方 LaserWindow 类）

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.controller is not None:
            self._grab_active = True
            g = event.globalPosition().toPoint()
            self._press_origin = g  # R28：抚摸/拎起分界 = 位移是否离开 60px 半径
            self.controller.on_grab(g, g)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._grab_active and self.controller is not None:
            self.controller.on_drag(event.globalPosition().toPoint(), self._press_origin)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        if event.button() != Qt.MouseButton.LeftButton:
            return  # 只认左键释放：右/中键不得打断进行中的左键拖拽
        if self._grab_active and self.controller is not None:
            self._grab_active = False
            self.controller.on_release(event.globalPosition().toPoint(), self._press_origin)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.controller is not None:
            self.controller.on_double_click(event.globalPosition().toPoint())


class LaserWindow(QWidget):
    """激光点覆盖窗：12×12 红点，全窗点击穿透（逗猫棒不挡用户操作，R30）。"""

    SIZE = 12

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.hide()

    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        try:
            painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
            painter.setBrush(QColor(230, 40, 40))  # 红点
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(2, 2, self.SIZE - 4, self.SIZE - 4)
        finally:
            painter.end()

    def place(self, x: float, y: float) -> None:
        """屏幕逻辑坐标 → 窗口位置（点居中）。"""
        self.move(round(x - self.SIZE / 2), round(y - self.SIZE / 2))
        if not self.isVisible():
            self.show()
        self.update()
