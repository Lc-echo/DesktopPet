"""资产加载层：旧 46 帧映射到动作序列。

数据流（只读）：
    img/DesktopPet/shimeN.png  →  AssetLibrary（按动作名取帧序列）
    assets/DesktopPet/         →  未来新素材（批1~5 生图并入后优先于旧帧）

铁律：
- img/DesktopPet 含手工手术帧（shime2/3），**只读，绝不写入**（AGENTS.md §3）；
- 帧统一 128×128 RGBA、地面线 y=118、角色朝左（引擎镜像向右）；
- 旧帧→动作映射只覆盖 M1 需要的动作；新素材入库后按动作 ID 优先。
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LEGACY_DIR = PROJECT_ROOT / "img" / "DesktopPet"
NEW_DIR = PROJECT_ROOT / "assets" / "DesktopPet"

#: 画布与地面线。实测约定（46 帧底缘分布）：地面动作脚底贴画布底缘 y=128，
#: 悬空动作（跳/落/拎/倒挂）自然收起（设计 §7.1 的"y=118"为笔误，已按实测修正）。
CANVAS = 128
GROUND_Y = 128  # 脚底基准 = 画布底缘；物理坐标 (x,y) 即脚底中心

#: 旧帧 → 动作映射。值 = [(帧文件名, 停留毫秒), ...]，按播放顺序。
#: ⚠ hold 值须与 actions.yaml 的 per_frame_ms 保持一致（运行时真源是 YAML；
#:   此处供 action_frames 新素材回退路径与测试校验，漂移即设计意图失真）。
#: M1 只列骨架动作；M2/M3 动作随新素材批次补入。
LEGACY_ACTION_MAP: dict[str, list[tuple[str, int]]] = {
    "idle": [("shime1", 900)],                       # 站立（微动层程序化呼吸）
    "walk": [("shime2", 180), ("shime3", 180)],      # 两相步态（新素材后换 8 帧四拍）
    "drag": [("shime5", 160), ("shime6", 160)],      # 被拎两相
    "fall": [("shime4", 120)],                       # 坠落
    "land": [("shime18", 130), ("shime19", 130)],    # 落地压扁→回弹
    "sit": [("shime11", 900)],                       # 端坐
    "jump": [("shime22", 500)],                      # 腾空（抛物线由物理驱动）
    "climb": [("shime12", 220), ("shime13", 220)],   # 爬墙两相（垂直位移由物理驱动）
    "hang": [("shime23", 700), ("shime24", 260), ("shime25", 700), ("shime24", 260)],
    # 倒挂摆动：23(挂)↔24(摆)↔25(另一侧)↔24，端点停顿（旧引擎步态惯例）
    # —— 旧资产富动作（R20，零新素材）——
    "loaf": [("shime21", 900)],                      # 趴成猫面包
    "sneak": [("shime20", 260)],                     # 压低潜行（慢速位移）
    "look_around": [("shime15", 500), ("shime16", 500), ("shime17", 500)],  # 站立转头张望
    "sit_look": [("shime26", 500), ("shime27", 400), ("shime28", 500), ("shime29", 400)],  # 坐姿转头
    "groom": [("shime30", 700)],                     # 舔毛（单帧占位，批2 出 6 帧组）
    "tail_sway": [("shime31", 400), ("shime32", 400), ("shime33", 400)],   # 坐姿晃腿
}

#: 每个动作允许可视的状态层（设计 §3.1），越界即配置错误（fail fast）。
ACTION_STATES: dict[str, frozenset[str]] = {
    "idle": frozenset({"Ground"}),
    "walk": frozenset({"Ground"}),
    "drag": frozenset({"Dragged"}),
    "fall": frozenset({"Air"}),
    "land": frozenset({"Ground"}),
    "sit": frozenset({"Ground"}),
    "jump": frozenset({"Air"}),
    "climb": frozenset({"WallL", "WallR"}),
    "hang": frozenset({"Ceiling"}),
    "loaf": frozenset({"Ground"}),
    "sneak": frozenset({"Ground"}),
    "look_around": frozenset({"Ground"}),
    "sit_look": frozenset({"Ground"}),
    "groom": frozenset({"Ground"}),
    "tail_sway": frozenset({"Ground"}),
}


@dataclass(frozen=True)
class Frame:
    """一帧：128×128 RGBA + 来源名（调试/日志用）。"""

    image: Image.Image
    name: str
    hold_ms: int


class AssetError(RuntimeError):
    """资产缺失/规格不符（fail fast，禁止静默降级）。"""


class AssetLibrary:
    """加载并缓存帧资产。加载时即校验规格，坏数据在启动期暴露。"""

    def __init__(self, legacy_dir: Path = LEGACY_DIR, new_dir: Path = NEW_DIR) -> None:
        self._legacy_dir = legacy_dir
        self._new_dir = new_dir
        self._frames: dict[str, Frame] = {}
        self._load_legacy()
        self._load_new_if_present()
        self._validate_map()

    # -- 加载 ------------------------------------------------------------

    def _load_legacy(self) -> None:
        if not self._legacy_dir.is_dir():
            raise AssetError(f"旧帧目录不存在: {self._legacy_dir}")
        for path in sorted(self._legacy_dir.glob("shime*.png")):
            self._frames[path.stem] = self._load_checked(path)

    def _load_new_if_present(self) -> None:
        """新素材按 {动作}_{帧号}.png 命名（设计 §7.1）；同名动作优先于旧帧。"""
        if not self._new_dir.is_dir():
            return
        for path in sorted(self._new_dir.glob("*_??.png")):
            action = path.name.rsplit("_", 1)[0]
            if action in LEGACY_ACTION_MAP:
                self._frames[f"new:{path.stem}"] = self._load_checked(path)

    @staticmethod
    def _load_checked(path: Path) -> Frame:
        img = Image.open(path)
        img.load()
        if img.size != (CANVAS, CANVAS):
            raise AssetError(f"{path.name}: 尺寸 {img.size} ≠ {(CANVAS, CANVAS)}")
        if img.mode != "RGBA":
            img = img.convert("RGBA")
        return Frame(image=img, name=path.stem, hold_ms=0)

    def _validate_map(self) -> None:
        missing = [
            fname
            for frames in LEGACY_ACTION_MAP.values()
            for fname, _ in frames
            if fname not in self._frames
        ]
        if missing:
            raise AssetError(f"映射引用了不存在的帧: {sorted(set(missing))}")

    # -- 查询 ------------------------------------------------------------

    def frame(self, name: str) -> Frame:
        try:
            return self._frames[name]
        except KeyError as exc:
            raise AssetError(f"未知帧: {name}") from exc

    @lru_cache(maxsize=None)  # noqa: B019 — 全局只读缓存，进程级单库
    def action_frames(self, action: str) -> tuple[Frame, ...]:
        """动作 → 帧序列。优先新素材目录，缺省回退旧帧映射。"""
        new_prefix = f"new:{action}_"
        new_frames = [
            self._frames[k]
            for k in sorted(k for k in self._frames if k.startswith(new_prefix))
        ]
        if new_frames:
            return tuple(new_frames)
        if action not in LEGACY_ACTION_MAP:
            raise AssetError(f"未知动作: {action}")
        return tuple(
            Frame(self.frame(fname).image, fname, hold_ms)
            for fname, hold_ms in LEGACY_ACTION_MAP[action]
        )

    def action_names(self) -> list[str]:
        return sorted(LEGACY_ACTION_MAP)


def load_library() -> AssetLibrary:
    """进程级入口。测试可注入目录。"""
    return AssetLibrary()
