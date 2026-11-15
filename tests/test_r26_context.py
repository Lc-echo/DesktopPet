"""第26轮验证：调度 v2 时段情境因子（晨昏峰/深夜/午后/无因子回退）。"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.scheduler import DEFAULT_POOL, IdleScheduler, time_factor


def dist_for_hour(hour, n=4000):
    s = IdleScheduler(rng=random.Random(100 + hour))
    s.set_context_factor(lambda a: time_factor(a, hour))
    cnt = {k: 0 for k in DEFAULT_POOL}
    for _ in range(n):
        cnt[s.pick()] += 1
    return {k: v / n for k, v in cnt.items()}


def main() -> int:
    dawn = dist_for_hour(7)
    night = dist_for_hour(2)
    print(f"晨峰7点 walk={dawn['walk']:.3f} / 深夜2点 walk={night['walk']:.3f}")
    assert dawn["walk"] > night["walk"] * 1.8
    assert night["loaf"] > dawn["loaf"]
    noon = dist_for_hour(13)
    assert noon["loaf"] > dawn["loaf"], "午后 loaf 应高于晨峰"

    s2 = IdleScheduler(rng=random.Random(1))
    d0 = {k: 0 for k in DEFAULT_POOL}
    for _ in range(2000):
        d0[s2.pick()] += 1
    assert abs(d0["walk"] / 2000 - 0.22) < 0.06
    print("无因子回退=基权重 OK")
    print("ROUND26 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
