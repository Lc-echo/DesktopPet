"""第8轮验证：呼吸微动层（纯函数断言 + offscreen 实渲染 bbox 高度变化）。"""
import io
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PyQt6.QtCore import QPoint

from pet.render import (BREATHING_ACTIONS, BREATHE_AMP, BREATHE_PERIOD_MS,
                        SpriteTransform, breathe_scale, feet_pivot, transform_for)


def test_pure() -> None:
    # 相位：t=0 → 1.0；半周期 → 1+AMP；全周期回到 1.0
    s0 = breathe_scale("idle", 0)
    s_half = breathe_scale("idle", BREATHE_PERIOD_MS / 2)
    s_full = breathe_scale("idle", BREATHE_PERIOD_MS)
    print(f"[1] 呼吸曲线: t0={s0:.4f} half={s_half:.4f} full={s_full:.4f}")
    assert abs(s0 - 1.0) < 1e-9 and abs(s_full - 1.0) < 1e-9
    assert abs(s_half - (1.0 + BREATHE_AMP)) < 1e-3
    # 半余弦整流：永远 ≥1.0（不缩小，脚不穿模）
    assert all(breathe_scale("idle", t) >= 1.0 - 1e-9
               for t in range(0, int(BREATHE_PERIOD_MS), 50))
    # 非停驻动作不呼吸
    assert breathe_scale("walk", 1200) == 1.0
    assert breathe_scale("fall", 1200) == 1.0
    assert breathe_scale(None, 1200) == 1.0
    print(f"[2] 半余弦整流 + 非停驻动作不呼吸 OK（作用集={sorted(BREATHING_ACTIONS)}）")

    # 枢轴 = 帧画布底缘中点（窗口偏移 32,32 → (96,160)）
    px, py = feet_pivot(32, 32)
    assert (px, py) == (96.0, 160.0)
    tf = transform_for("idle", 1200, (32, 32))
    assert isinstance(tf, SpriteTransform) and tf.pivot_x == 96.0 and tf.sy > 1.0
    print(f"[3] 枢轴/变换 OK: pivot=({tf.pivot_x},{tf.pivot_y}) sy={tf.sy:.4f}")


def test_rendered() -> None:
    from PIL import Image
    from PyQt6.QtCore import QBuffer
    from PyQt6.QtTest import QTest
    from PyQt6.QtWidgets import QApplication

    import random as _random
    from pet.app import PetApp
    from pet.scheduler import DEFAULT_POOL, IdleScheduler, PoolEntry

    # idle-only 池（呼吸只在 idle/sit 生效，必须确定性停在 idle 上测量）
    pool = {"idle": PoolEntry(weight=1.0, min_ms=3000, max_ms=3000)}
    app = QApplication.instance() or QApplication(sys.argv)
    pet = PetApp(app, show=False,
                 scheduler=IdleScheduler(pool=pool, rng=_random.Random(5)))

    def content_height() -> int:
        img = pet.window.grab().toImage()
        buf = QBuffer()
        buf.open(QBuffer.OpenModeFlag.ReadWrite)
        img.save(buf, "PNG")
        pil = Image.open(io.BytesIO(bytes(buf.data())))
        bbox = pil.getchannel("A").getbbox()
        return bbox[3] - bbox[1] if bbox else 0

    # 强制 idle：拖起再放地上 → land → idle（避开调度抽签不确定性）
    pet.on_grab(QPoint(96, 90))
    pet.on_release(QPoint(96, 90))
    QTest.qWait(400)
    assert pet.mascot.action_id in ("idle", "sit"), pet.mascot.action_id
    h1 = content_height()
    QTest.qWait(int(BREATHE_PERIOD_MS / 2))  # 半个呼吸周期
    h2 = content_height()
    print(f"[4] 实渲染内容高度: {h1} → {h2}（呼吸 Δ={h2 - h1}px）")
    assert abs(h2 - h1) >= 1, "呼吸应产生可测的高度变化"
    print("[4] 实渲染呼吸 OK")


def main() -> int:
    test_pure()
    test_rendered()
    print("ROUND8 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
