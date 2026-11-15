"""第3轮验证：动作定义加载 + 状态机（帧推进/打断/位移）。纯逻辑，无需窗口。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.actions import Priority, default_actions
from pet.assets import LEGACY_ACTION_MAP
from pet.assets import load_library
from pet.state import Mascot


def main() -> int:
    lib = load_library()
    defs = default_actions(lib)
    print("[1] 动作定义:", sorted(defs))
    assert set(defs) == set(LEGACY_ACTION_MAP)  # 单一真源

    # legacy 回退解析：walk 应解析为 shime2/shime3
    print("[2] walk frames:", defs["walk"].frames)
    assert defs["walk"].frames == ("shime2", "shime3")
    assert defs["drag"].frames == ("shime5", "shime6")

    # 帧推进：walk 180ms/帧，两帧循环。tick(180) 后帧已切换，故先查初始帧。
    m = Mascot(lib, defs, x=500, y=900)
    assert m.start_action("walk")
    f0, mir0 = m.current_frame()
    assert f0.name == "shime2" and mir0 is False  # 朝左不镜像
    m.tick(180)
    f1, _ = m.current_frame()
    assert f1.name == "shime3", f1.name
    m.tick(180)
    assert m.current_frame()[0].name == "shime2" and m.loop_count == 1
    print("[3] 帧推进 OK: shime2→shime3→shime2, loop_count=1")

    # 位移：walk 基准 28px/s × 实例变体 scale（r18），朝左 x 递减；朝右镜像
    x0 = m.x
    m.tick(1000)
    dx = m.x - x0
    expected = -28 * m.action.speed_scale
    print(f"[4] 朝左 1s 位移 {dx:+.1f}px（期望 {expected:+.1f}，scale={m.action.speed_scale:.2f}）")
    assert abs(dx - expected) < 1e-6
    m.facing_left = False
    m.tick(500)
    assert m.x > x0 - 28
    mir = m.current_frame()[1]
    print("[4] 朝右镜像:", mir)
    assert mir is True

    # 打断仲裁：walk(P3, interruptible_by=P2) 可被 P0/P1/P2 打断，不可被 P3 打断
    assert m.start_action("drag"), "P0 应可打断 walk"
    assert m.action_id == "drag"
    m2 = Mascot(lib, defs, x=0, y=0)
    m2.start_action("idle")
    assert not m2.start_action("walk"), "P3 不可打断 idle(P3,≤P2)"
    assert m2.action_id == "idle"
    assert m2.start_action("drag"), "P0 可打断 idle"
    print("[5] 打断仲裁 OK：P3✗ P0✓")

    # 非循环动作播完自动结束（land 两帧×130ms）
    m3 = Mascot(lib, defs, x=0, y=0)
    m3.start_action("land")
    m3.tick(260)
    assert m3.action is None, "land 播完应置空"
    print("[6] 非循环动作播完结束 OK")

    # 校验器：interruptible_by < priority 应在加载期报错
    import pet.actions as A

    bad = Path(A.__file__).parent / ".bad_actions.yaml"
    bad.write_text(
        "x:\n  frames: [legacy:]\n  priority: 1\n  interruptible_by: 3\n  loop: true\n",
        encoding="utf-8",
    )
    try:
        A.load_actions(bad)
    except ValueError as exc:
        print("[7] 配置校验 fail-fast OK:", str(exc)[:40], "…")
    finally:
        bad.unlink()

    print("ROUND3 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
