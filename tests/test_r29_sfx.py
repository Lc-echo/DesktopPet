"""第29轮验证：声音层（占位 WAV 合成、播放器配置接线、静音、purge、fail-fast）。

⚠ 无音频化设计（2026-11-14）：**绝不调用真实 QSoundEffect.play()**。其 FFmpeg 音频
线程在退出/清理时可能永久挂死（stdout=PIPE 下 ExitProcess 死锁，实测留尸 7 个
terminating 进程，只能重启清除）。真实出声无法在无头环境断言、本来就靠人工验收，
故本测试用桩对象替换 QSoundEffect，程序化验证 Sfx 的全部可断言逻辑；占位 WAV
合成在临时目录验证幂等与格式，不污染仓库音频文件。
"""
import sys
import tempfile
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pet.sfx as sfx_mod
from pet.sfx import MASTER_VOLUME, Sfx, generate_placeholder_wavs


class _StubEffect:
    """QSoundEffect 桩：只记录调用，不触碰 Qt 音频后端。"""

    def __init__(self) -> None:
        self.source = None
        self.volume = None
        self.play_count = 0
        self.stop_count = 0

    def setSource(self, url) -> None:  # noqa: N802 (Qt 命名)
        self.source = url

    def setVolume(self, v: float) -> None:  # noqa: N802
        self.volume = v

    def play(self) -> None:
        self.play_count += 1

    def stop(self) -> None:
        self.stop_count += 1


def main() -> int:
    # 1) 占位 WAV 合成：幂等 + 16-bit mono 22.05kHz 格式（临时目录，不污染仓库）
    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        made = generate_placeholder_wavs(tmp_dir)
        assert sorted(made) == ["chirp", "purr", "tap"], made
        for f in tmp_dir.glob("*.wav"):
            with wave.open(str(f), "rb") as w:
                assert w.getnframes() > 0 and w.getframerate() == 22050, f
                assert w.getsampwidth() == 2 and w.getnchannels() == 1, f
        assert generate_placeholder_wavs(tmp_dir) == [], "幂等：二次应为空"
    print("[1] WAV 合成幂等 + 格式 OK")

    # 2) 播放器逻辑（桩注入，零 Qt 音频参与）
    sfx_mod.QSoundEffect = _StubEffect
    s = Sfx(volume=0.42)
    for name in s.NAMES:
        e = s._effect(name)
        assert e.volume == 0.42, name
    purr = s._effect("purr")
    assert purr.source.toLocalFile().endswith("purr.wav"), purr.source
    s.play("purr")
    s.play("tap")
    assert purr.play_count == 1 and s._effect("tap").play_count == 1
    s.play("purr")  # 二次播放
    assert purr.play_count == 2
    print("[2] 配置接线（音量/来源）+ 播放计数 OK")

    # 3) 静音
    s.set_muted(True)
    s.play("purr")
    assert s.muted and purr.play_count == 2, "静音时不应播放"
    s.set_muted(False)
    assert not s.muted
    print("[3] 静音开关 OK")

    # 4) purge_loop：只停循环类音效
    s.purge_loop("purr")
    assert purr.stop_count == 1 and s._effect("tap").stop_count == 0
    print("[4] purge_loop OK")

    # 5) 未知音效 fail-fast（muted=False 下才走到查表，桩不会被创建）
    try:
        s.play("bark")
    except ValueError:
        print("[5] 未知音效 fail-fast OK")
    else:
        raise AssertionError("未知音效应报错")

    print("ROUND29 TEST PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
