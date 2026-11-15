"""第12轮验证：squash & stretch（拉伸按 |vy|、落地压扁脉冲、面积近似守恒）。"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pet.render import (SQUASH_DEPTH, STRETCH_MAX, STRETCH_V_REF,
                        transform_for)

OFF = (32, 32)


def main() -> int:
    # 1) 空中拉伸：jump/fall 且 |vy| 大 → sy>1、sx<1、面积近似守恒
    for action, vy in (("jump", -600.0), ("fall", 650.0)):
        tf = transform_for(action, 0, OFF, vy=vy)
        area = tf.sx * tf.sy
        print(f"[1] {action} vy={vy:+.0f}: sy={tf.sy:.3f} sx={tf.sx:.3f} 面积={area:.3f}")
        assert tf.sy > 1.05 and tf.sx < 1.0
        assert abs(area - 1.0) < 0.03
    # 拉伸上限
    tf = transform_for("fall", 0, OFF, vy=2000.0)
    assert tf.sy <= 1.0 + STRETCH_MAX + 1e-9
    print(f"[1b] 拉伸封顶 sy={tf.sy:.3f} ≤ {1 + STRETCH_MAX}")

    # 2) 停驻动作不拉伸（idle 呼吸仍生效）
    tf_idle = transform_for("idle", 1200, OFF)
    assert 1.0 <= tf_idle.sy <= 1.016 and abs(tf_idle.sx - 1.0) < 1e-9
    tf_walk = transform_for("walk", 0, OFF, vy=500.0)
    assert tf_walk.sy == 1.0 and tf_walk.sx == 1.0, "walk 不拉伸"
    print("[2] walk 不拉伸、idle 只呼吸 OK")

    # 3) 落地压扁脉冲：s=1 → sy≈0.9、sx≈1.08；衰减后回 1
    tf_sq = transform_for("land", 0, OFF, squash=1.0)
    print(f"[3] squash=1: sy={tf_sq.sy:.3f} sx={tf_sq.sx:.3f}（深度 {SQUASH_DEPTH}）")
    assert abs(tf_sq.sy - (1.0 - SQUASH_DEPTH)) < 1e-9
    assert tf_sq.sx > 1.05
    tf_sq0 = transform_for("land", 0, OFF, squash=0.0)
    assert tf_sq0.sy == 1.0 and tf_sq0.sx == 1.0

    # 4) 全链路：真实跳跃落地瞬间 squash>0，随后衰减到 0
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication

    import random as _random
    from pet.app import PetApp
    from pet.scheduler import DEFAULT_POOL, IdleScheduler, PoolEntry

    app = QApplication.instance() or QApplication(sys.argv)
    pet = PetApp(app, show=False,
                 scheduler=IdleScheduler(pool={k: PoolEntry(e.weight, 3000, 3000)
                                           for k, e in DEFAULT_POOL.items()},
                                         rng=_random.Random(9)))
    QTest.qWait(100)
    assert pet.jump()
    QTest.qWait(1000)  # 滞空 ≈0.93s → 落地后 land 中
    assert pet.mascot.action_id == "land" and pet._squash > 0.0, \
        (pet.mascot.action_id, pet._squash)
    sq_peak = pet._squash
    QTest.qWait(200)
    assert pet._squash < sq_peak, "压扁应衰减"
    print(f"[4] 落地脉冲 {sq_peak:.2f} → 衰减 {pet._squash:.2f} OK")

    print("ROUND12 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
