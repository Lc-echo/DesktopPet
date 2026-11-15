"""第7轮验证：空闲调度 v1（加权池/防重复/到期换动作/打断恢复）。

前半：纯逻辑（种子确定）；后半：offscreen 全链路 8s 观察动作流。
"""
import os
import sys
from collections import Counter
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import random

from PyQt6.QtCore import QPoint

from pet.app import PetApp
from pet.scheduler import DEFAULT_POOL, IdleScheduler


def test_pure_logic() -> None:
    rng = random.Random(42)
    s = IdleScheduler(rng=rng)
    picks = [s.pick() for _ in range(2000)]
    cnt = Counter(picks)
    total = sum(cnt.values())
    dist = {k: v / total for k, v in cnt.items()}
    print(f"[1] 分布（2000 次, seed=42）: { {k: round(v, 2) for k, v in dist.items()} }")
    assert set(dist) == set(DEFAULT_POOL)
    # R20 起池扩到 9 动作：按权重动态校验（2000 次抽样 σ≈0.006，容差 0.06≈10σ）
    for k, e in DEFAULT_POOL.items():
        assert abs(dist[k] - e.weight) < 0.06, (k, dist[k], e.weight)

    # 防重复（修正后的契约）：绝不与最近一次相同（300 次零背靠背）
    s2 = IdleScheduler(rng=random.Random(7))
    seq = []
    for _ in range(300):
        p = s2.pick()
        s2.note(p)
        seq.append(p)
    back_to_back = [(seq[i], seq[i + 1]) for i in range(len(seq) - 1) if seq[i] == seq[i + 1]]
    assert not back_to_back, f"出现背靠背重复: {back_to_back[:3]}"
    triples = [seq[i:i + 3] for i in range(len(seq) - 2)]
    assert all(len(set(t)) >= 2 for t in triples), f"出现三连同动作: {triples[:3]}"
    print("[2] 防重复 OK（300 次无背靠背、无三连）")

    # 时长武装：note 后 remaining 在区间内，tick 递减，到期 expired
    s3 = IdleScheduler(rng=random.Random(1))
    s3.note("idle")
    lo, hi = DEFAULT_POOL["idle"].min_ms, DEFAULT_POOL["idle"].max_ms
    assert lo <= s3._remaining_ms <= hi
    s3.tick(hi)
    assert s3.expired()
    assert s3.managed("idle") and not s3.managed("walk")
    print(f"[3] 时长武装+到期 OK（remaining={s3._remaining_ms}ms after tick {hi}ms）")


def test_app_integration() -> None:
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication

    # DI：种子化短时长池（1.2~1.5s）→ 8s 内必然 ≥4 次切换（确定性，消除时序脆弱）
    import random as _random
    from pet.scheduler import PoolEntry

    short_pool = {
        k: PoolEntry(weight=e.weight, min_ms=1200, max_ms=1500)
        for k, e in DEFAULT_POOL.items()
    }
    app = QApplication.instance() or QApplication(sys.argv)
    pet = PetApp(app, show=False,
                 scheduler=IdleScheduler(pool=short_pool, rng=_random.Random(3)))
    seen: list[str] = []
    for _ in range(160):  # ~8s @50ms
        QTest.qWait(50)
        aid = pet.mascot.action_id
        if not seen or seen[-1] != aid:
            seen.append(aid)
    print(f"[4] 8s 动作流（短时长池）: {seen}")
    assert set(seen) <= set(DEFAULT_POOL), seen  # R20: 9 动作池
    assert len(seen) >= 4, f"8s 内应 ≥4 次切换，实际 {len(seen)}"
    # 空档卡死回归：拖拽打断托管动作 → 松手 → 恢复动作流
    pet.on_grab(QPoint(96, 90), QPoint(96, 90))
    pet.on_release(QPoint(96, 90), QPoint(96, 90))
    QTest.qWait(600)
    assert pet.mascot.action_id in tuple(DEFAULT_POOL) + ("land",)  # R20: 9 动作池, pet.mascot.action_id
    print("[5] 打断后恢复动作流 OK")


def main() -> int:
    test_pure_logic()
    test_app_integration()
    print("ROUND7 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
