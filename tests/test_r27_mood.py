"""第27轮验证：情绪系统（好感/饥饿/原子存档/损坏自恢复/调度因子/mood_tag）。"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.mood import HUNGER_DECAY_PER_SEC, STATE_PATH, Mood

TMP_STATE = Path(__file__).resolve().parent.parent / "pet_state_test.json"


def main() -> int:
    # 清理测试存档
    if TMP_STATE.exists():
        TMP_STATE.unlink()
    m = Mood(TMP_STATE)
    assert m.favor == 50.0 and m.hunger == 80.0
    print("[1] 默认档 OK（无存档文件时）")

    # 2) 好感/饥饿边界钳制
    m.add_favor(200)
    assert m.favor == 100.0
    m.annoy(500)
    assert m.favor == 0.0
    m.feed(1000)
    assert m.hunger == 100.0
    print("[2] 边界钳制 OK")

    # 3) 饥饿衰减速率：1s → 1/600
    m.hunger = 50.0
    m.tick(1.0)
    assert abs(m.hunger - (50.0 - HUNGER_DECAY_PER_SEC)) < 1e-9
    m.tick(600.0)
    assert abs(m.hunger - 49.0) < 0.01
    print(f"[3] 衰减速率 OK（10 分钟 -1）")

    # 4) 饥饿影响行为权重（玩耍类 ×0.5）
    m.hunger = 30.0
    assert m.is_hungry
    assert m.factor("walk") == 0.5 and m.factor("sneak") == 0.5
    assert m.factor("loaf") == 1.0
    m.hunger = 90.0
    assert m.factor("walk") == 1.0
    print("[4] 饥饿因子 OK")

    # 5) 原子存档：save 后 JSON 有效 + 无 .tmp 残留
    m.favor = 77.0
    m.save()
    assert TMP_STATE.exists() and not TMP_STATE.with_suffix(".tmp").exists()
    data = json.loads(TMP_STATE.read_text(encoding="utf-8"))
    assert data["favor"] == 77.0
    print("[5] 原子存档 OK")

    # 6) 损坏自恢复：写坏文件 → 加载回默认
    TMP_STATE.write_text("{broken json!!", encoding="utf-8")
    m2 = Mood(TMP_STATE)
    assert m2.favor == 50.0 and m2.hunger == 80.0
    print("[6] 损坏自恢复 OK（重建默认档，不崩溃）")

    # 7) mood_tag（禁 HUD：仅文字）
    m2.favor = 85.0
    assert m2.mood_tag() == "超开心"
    m2.hunger = 20.0
    assert m2.mood_tag() == "有点饿"
    m2.hunger = 90.0
    m2.favor = 15.0
    assert m2.mood_tag() == "有点小情绪"
    print("[7] mood_tag OK")

    # 清理
    TMP_STATE.unlink(missing_ok=True)
    STATE_PATH.unlink(missing_ok=True)
    print("ROUND27 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
