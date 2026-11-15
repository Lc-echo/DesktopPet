"""动作定义层：YAML 加载 + 运行时数据类。

动作定义来源：`pet/actions.yaml`（M1 单文件；动作多了再拆目录）。
格式遵循设计 v2 §3.3：frames/frame_ms/loop/move/states/interruptible/on_end。
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import IntEnum
from pathlib import Path

import yaml

from pet.assets import AssetLibrary, LEGACY_ACTION_MAP

ACTIONS_FILE = Path(__file__).resolve().parent / "actions.yaml"


class Priority(IntEnum):
    """打断仲裁（设计 §3.2）：数值越小越紧急。"""

    P0 = 0  # 用户强制：拖拽/抛掷/抚摸
    P1 = 1  # 反射：被拍打/被戳
    P2 = 2  # 环境事件：坠落/道具出现/节日
    P3 = 3  # 自主行为：空闲池


#: move 类型（渲染/物理共用）
MOVE_NONE = "none"
MOVE_LINEAR = "linear"


@dataclass(frozen=True)
class MoveSpec:
    kind: str = MOVE_NONE
    speed: float = 0.0  # px/s（逻辑）


@dataclass(frozen=True)
class ActionDef:
    """一个动作的静态定义。frames 为帧名序列（由 AssetLibrary 解析）。"""

    id: str
    frames: tuple[str, ...]
    frame_ms: int
    loop: bool
    priority: Priority
    #: 允许打断本动作的最低紧急度（数值 ≤ 此值可打断；P3 自主切换走 on_end 不算打断）
    interruptible_by: Priority
    move: MoveSpec
    states: tuple[str, ...]
    on_end: str = "stay"  # stay | idle_pool | fall
    per_frame_ms: tuple[int, ...] = field(default=())

    def hold_ms(self, index: int) -> int:
        if self.per_frame_ms:
            return self.per_frame_ms[index % len(self.per_frame_ms)]
        return self.frame_ms


def _build(action_id: str, raw: dict) -> ActionDef:
    mv = raw.get("move") or {}
    return ActionDef(
        id=action_id,
        frames=tuple(raw["frames"]),
        frame_ms=int(raw.get("frame_ms", 180)),
        loop=bool(raw.get("loop", True)),
        priority=Priority(raw.get("priority", Priority.P3)),
        interruptible_by=Priority(raw.get("interruptible_by", Priority.P2)),
        move=MoveSpec(mv.get("type", MOVE_NONE), float(mv.get("speed", 0.0))),
        states=tuple(raw.get("states", ("Ground",))),
        on_end=raw.get("on_end", "stay"),
        per_frame_ms=tuple(raw["per_frame_ms"]) if "per_frame_ms" in raw else (),
    )


def load_actions(path: Path = ACTIONS_FILE) -> dict[str, ActionDef]:
    """YAML → {动作ID: ActionDef}。校验：帧引用存在、interruptible_by ≤ priority。"""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    defs: dict[str, ActionDef] = {}
    for action_id, raw in (data or {}).items():
        d = _build(action_id, raw)
        # 合法不变式：允许打断本动作的级别必须 ≥ 自身紧急度（数值 ≤ priority）。
        # 反例：P0 拖拽若声明可被 P2 打断 = 更不紧急的级别打断用户强制动作 → 配置错误。
        if d.interruptible_by > d.priority:
            raise ValueError(
                f"{action_id}: interruptible_by({d.interruptible_by}) > priority({d.priority}) —— "
                "更不紧急的级别不允许打断本动作"
            )
        # 帧推进不变式：hold_ms 必须 >0，否则 Mascot.tick 的 while 循环死循环（UI 冻结）。
        if d.frame_ms <= 0 or any(v <= 0 for v in d.per_frame_ms):
            raise ValueError(f"{action_id}: frame_ms/per_frame_ms 必须 >0（防帧推进死循环）")
        defs[action_id] = d
    return defs


def default_actions(lib: AssetLibrary, path: Path = ACTIONS_FILE) -> dict[str, ActionDef]:
    """加载 YAML 并对旧资产回退：frames 缺失时用 LEGACY_ACTION_MAP。"""
    defs = load_actions(path)
    for action_id, d in defs.items():
        resolved = []
        for fname in d.frames:
            if not isinstance(fname, str):
                raise ValueError(
                    f"{action_id}: 帧名必须是字符串（YAML 流式序列中含冒号的裸词会被解析为 dict，"
                    f"需加引号），得到: {fname!r}"
                )
            if fname.startswith("legacy:"):
                legacy = LEGACY_ACTION_MAP.get(action_id)
                if legacy is None:
                    raise ValueError(f"{action_id}: 无旧帧回退")
                resolved.extend(name for name, _ in legacy)
            else:
                resolved.append(fname)
        # 用 replace 重建（字段顺序变化不会静默漏传，优于按位置重排）
        if tuple(resolved) != d.frames:
            defs[action_id] = replace(d, frames=tuple(resolved))
    # 帧存在性校验（fail fast）
    for action_id, d in defs.items():
        for fname in d.frames:
            lib.frame(fname)
    return defs
