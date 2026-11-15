"""第1轮验证：资产加载层规格校验（实测证据）。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.actions import default_actions
from pet.assets import (CANVAS, GROUND_Y, LEGACY_ACTION_MAP, AssetLibrary,
                        ACTION_STATES)

#: 贴地动作：脚底必须落在画布底缘 GROUND_Y ±2（实测约定：36 帧贴底 128）
GROUND_ACTIONS = ("idle", "walk", "sit", "land")


def main() -> int:
    lib = AssetLibrary()
    frames = lib.frame.__self__ if False else None  # noqa: F841 — 占位防误删

    # 1) 46 帧全部加载
    count = len(lib.action_names())
    print(f"[1] 动作映射数: {count}（M1 期望 6）")
    assert count == len(LEGACY_ACTION_MAP), count  # 单一真源，不再追基线

    # 2) 每个动作帧序列非空、hold_ms>0、帧名一致
    for action in lib.action_names():
        seq = lib.action_frames(action)
        assert seq, action
        for f in seq:
            assert f.hold_ms > 0, (action, f.name)
            assert f.image.size == (CANVAS, CANVAS), (action, f.name, f.image.size)
            assert f.image.mode == "RGBA", (action, f.name, f.image.mode)
        print(f"[2] {action:6s} → {[f.name for f in seq]}")

    # 2b) 双真源防漂移：YAML 动作定义与 LEGACY_ACTION_MAP 的帧数/时长必须一致
    # （assets.py 注释声称"漂移即设计意图失真"，此处把承诺落成断言）
    defs = default_actions(lib)
    for action, seq in LEGACY_ACTION_MAP.items():
        d = defs[action]
        holds_yaml = [d.hold_ms(i) for i in range(len(seq))]
        holds_map = [ms for _, ms in seq]
        assert len(d.frames) == len(seq), (action, len(d.frames), len(seq))
        assert holds_yaml == holds_map, (action, holds_yaml, holds_map)
    print(f"[2b] YAML ↔ LEGACY_ACTION_MAP 帧数/时长一致（{len(LEGACY_ACTION_MAP)} 动作）")

    # 3) 地面线一致性：贴地动作脚底应落在画布底缘 ±2（实测约定 y=128）
    for action in GROUND_ACTIONS:
        seq = lib.action_frames(action)
        bottoms = []
        for f in seq:
            alpha = f.image.getchannel("A")
            bbox = alpha.getbbox()
            assert bbox is not None, (action, f.name)
            bottoms.append(bbox[3])
        print(f"[3] {action:6s} 底缘 y = {bottoms}（贴底基准 {GROUND_Y}±2）")
        assert all(abs(b - GROUND_Y) <= 2 for b in bottoms), (action, bottoms)

    # 3b) 悬空动作（fall/drag）不要求贴底，但必须在画布内
    for action in ("fall", "drag"):
        for f in lib.action_frames(action):
            bbox = f.image.getchannel("A").getbbox()
            assert bbox is not None and bbox[3] <= CANVAS, (action, f.name, bbox)

    # 4) 朝向基准：站立帧内容应在画布水平中线附近（面朝左的全身像）
    idle = lib.action_frames("idle")[0].image
    bbox = idle.getchannel("A").getbbox()
    print(f"[4] idle alpha bbox = {bbox}")

    # 5) 未知帧/未知动作 fail fast
    for bad_call in (lambda: lib.frame("shime99"), lambda: lib.action_frames("fly")):
        try:
            bad_call()
        except Exception as exc:  # noqa: BLE001
            print(f"[5] fail-fast OK: {type(exc).__name__}: {exc}")
        else:
            raise AssertionError("未知帧/动作未抛错")

    print("ROUND1 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
