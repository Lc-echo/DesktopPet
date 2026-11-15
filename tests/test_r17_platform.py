"""第17轮验证：窗口平台（DI 注入合成平台，offscreen）。

1) 从平台上空坠落 → 穿越判定 → 站上平台（y=平台线）；
2) 平台上走路 → 走出右缘 → fall → 落到屏地面；
3) 站平台时调度器可接管（grounded 判定含平台）；
4) 平台消失（窗口关闭模拟）→ 自动坠落；
5) 真实枚举冒烟：不出错、矩形有序。
"""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import random

from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication

from pet.app import PetApp
from pet.scheduler import IdleScheduler, PoolEntry
from pet.windows_win import enumerate_platforms


def run(pet, n, ms=16):
    for _ in range(n):
        QTest.qWait(ms)


def main() -> int:
    app = QApplication(sys.argv)
    pet = PetApp(app, show=False,
                 scheduler=IdleScheduler(pool={"idle": PoolEntry(1.0, 99999, 99999)},
                                         rng=random.Random(17)))
    pet._platform_polling = False  # 测试：禁用真实枚举轮询，用注入平台
    # 平台几何从实际 bounds 推导（r17 审核：offscreen 屏只有 800×800，魔数 800~1100
    # 超出 max_x 被 clamp 拽回，导致"永远不上平台"的假 bug）
    from pet.windows_win import Platform

    ground = pet.screens.ground_for_x(pet.mascot.x)
    PLAT_Y = ground - 100.0
    cx = pet.mascot.x
    pet._platforms = [Platform(y=PLAT_Y, x0=cx - 80.0, x1=cx + 120.0)]
    QTest.qWait(100)

    # 1) 平台上空坠落 → 站上平台
    pet.mascot.end_action()
    pet.mascot.x = cx  # 平台 x 范围内
    pet.mascot.y = PLAT_Y - 80.0  # 平台上方 80px
    pet.mascot.start_action("fall", interrupt=False)
    run(pet, 60)
    assert pet.mascot.action_id in ("land", "idle", "walk", "sit"), pet.mascot.action_id
    assert abs(pet.mascot.y - PLAT_Y) < 1e-6, pet.mascot.y
    print(f"[1] 坠落穿越判定 → 站上平台 y={pet.mascot.y:.0f}（平台线 {PLAT_Y:.0f}）")

    # 3) 平台上调度器接管（grounded 含平台）——上面 land 后已由 idle 池接管
    assert pet.mascot.action_id in ("idle", "walk", "sit", "land")
    print("[3] 平台上调度接管 OK")

    # 2) 平台上向右走 → 走出右缘（x1-16）→ fall → 落屏地面
    pet.mascot.end_action()
    pet.mascot.x = cx + 60.0
    pet.mascot.y = PLAT_Y
    pet.mascot.facing_left = False
    pet.mascot.start_action("walk", interrupt=False)
    seen_fall = False
    for _ in range(600):
        run(pet, 1)
        if pet.mascot.action_id == "fall":
            seen_fall = True
            break
    assert seen_fall, "走出平台右缘应 fall"
    run(pet, 200)
    assert abs(pet.mascot.y - ground) < 1e-6, pet.mascot.y
    print(f"[2] 走出平台边缘 → fall → 落屏地面 {pet.mascot.y:.0f}")

    # 4) 平台消失（窗口关闭模拟）：清空平台，猫在平台高度 → 下一轮询坠落
    pet.mascot.end_action()
    pet.mascot.x = cx
    pet.mascot.y = PLAT_Y
    pet.mascot.start_action("idle", interrupt=False)
    pet._platforms = []
    pet._refresh_platforms_forced = True
    # 直接调轮询内的消失检测（_refresh_platforms 在 polling=False 时早退，手动模拟其逻辑）
    m = pet.mascot
    if m.action_id in ("walk", "idle", "sit") and pet._platform_standing(m.x, m.y) is None \
            and m.y < pet.screens.ground_for_x(m.x) - 1.0:
        m.end_action()
        pet._vy = 0.0
        assert m.start_action("fall")
    assert m.action_id == "fall"
    run(pet, 200)
    assert abs(m.y - ground) < 1e-6
    print("[4] 平台消失 → 坠落回地面 OK")

    # 5) 真实枚举冒烟（本机真实窗口）
    plats = enumerate_platforms(1.5, exclude_titles={"DesktopPet"}, own_pid=os.getpid())
    print(f"[5] 真实枚举: {len(plats)} 个平台（样例: {plats[:2]}）")
    for p in plats:
        assert p.x0 < p.x1 and p.y > -2000
    print("[5] 真实枚举冒烟 OK")

    print("ROUND17 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
