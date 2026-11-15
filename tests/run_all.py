"""统一回归：顺序跑全部 27 项测试，输出 PASS/FAIL 矩阵。任一失败 → 退出码 1。

用法：python tests/run_all.py
（2026-11-14 补接 R26~R30 与 r2 六个孤儿测试；真屏类集中放末尾。）
"""
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
#: 单个测试子进程超时（秒）
TEST_TIMEOUT_S = 180
#: 失败且完全无输出时，耗时超过此值按超时报告（略小于 TEST_TIMEOUT_S 留出余量）
NEAR_TIMEOUT_S = 175
#: 失败时打印日志末尾的行数
FAIL_TAIL_LINES = 6
SUITE = [
    "test_r1_assets.py",
    "test_r3_state.py",
    "test_r5_bounds.py",
    "test_r7_scheduler.py",
    "test_r8_breathe.py",
    "test_r9_tray.py",
    "test_r26_context.py",    # R26 情境因子（纯逻辑）
    "test_r27_mood.py",       # R27 情绪系统（纯逻辑）
    "test_r28_petting.py",    # R28 抚摸/拎起
    "test_r30_laser.py",      # R30 激光点（强制 offscreen）
    "test_r11_jump.py",
    "test_r12_squash.py",
    "test_r13_climb.py",
    "test_r15_screens.py",
    "test_r16_crossscreen.py",
    "test_r17_platform.py",
    "test_r18_variants.py",
    "test_r19_tail.py",
    "test_r21_hangsway.py",
    "test_r22_edgejump.py",
    "test_r23_throttle.py",
    "test_r4_drag.py",        # 装配层后段（r6 教训：app.py 改动后必须重跑）
    "test_r6_gravity.py",
    "test_r2_window.py",      # 真屏窗口渲染+DPI
    "test_r29_sfx.py",        # 真屏音效（QSoundEffect 在 offscreen 下会挂起）
    "test_r10_hit_perf.py",   # 真屏探针+性能（~8s，放最后）
    "test_r14_ceiling.py",    # 真屏负 y 渲染（~8s）
]


def main() -> int:
    results: list[tuple[str, bool, float]] = []
    tmpdir = Path(tempfile.mkdtemp(prefix="pet_suite_"))
    for name in SUITE:
        t0 = time.perf_counter()
        # 输出走临时文件而非 PIPE：Qt 子进程（音频/多媒体线程）可能派生继承句柄的
        # 进程或卡死在退出 join，PIPE 会让父进程同步读卡死；文件句柄无此问题。
        out_path = tmpdir / f"{name}.log"
        try:
            with open(out_path, "w", encoding="utf-8") as out:
                proc = subprocess.run(
                    [sys.executable, str(HERE / name)],
                    stdout=out, stderr=subprocess.STDOUT, timeout=TEST_TIMEOUT_S,
                    cwd=str(HERE.parent),
                )
            dt = time.perf_counter() - t0
            ok = proc.returncode == 0
        except subprocess.TimeoutExpired:
            # 单个测试挂起只记 FAIL 并继续，不炸整个回归器
            dt = time.perf_counter() - t0
            ok = False
        output = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
        results.append((name, ok, dt))
        status = "PASS" if ok else "FAIL"
        print(f"{status}  {name}  ({dt:.1f}s)")
        if not ok:
            tail = output.strip().splitlines()[-FAIL_TAIL_LINES:]
            if not tail:
                reason = f"TIMEOUT {TEST_TIMEOUT_S}s" if dt > NEAR_TIMEOUT_S else "异常退出"
                tail = [f"无输出（{reason}）"]
            for line in tail:
                print("    |", line)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"\n{passed}/{len(results)} PASS")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
