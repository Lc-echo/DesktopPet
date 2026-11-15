"""声音层（R29，迭代 11 轮采纳项）。

原则（设计 §4.1 + 迭代 11 轮）：
- 短呼噜=抚摸持续音、爪垫 tap=走路极轻音、trill=打招呼；完整喵叫仅限需求场景（R30 饿）；
- 默认音量极低（0.15）+ 可静音（托盘 R32 接入）；
- 音效素材现状：**程序合成占位 WAV**（本模块自生成）——真实猫声音效在音效批次替换，
  文件名不变即零代码接入。

合成说明（wave 模块，无三方依赖）：
- purr.wav：55Hz 基频 × 25Hz 振幅调制（呼噜的滚动感）× 淡入淡出；
- tap.wav：9ms 快速衰减的 220Hz 短击（爪垫落地感）；
- chirp.wav：500→850Hz 上滑啁啾 0.14s（打招呼 trill 占位）。
"""
from __future__ import annotations

import math
import struct
import wave
from pathlib import Path
from typing import Callable

from PyQt6.QtCore import QUrl
from PyQt6.QtMultimedia import QSoundEffect

SAMPLE_RATE = 22050
SFX_DIR = Path(__file__).resolve().parent / "sfx"
#: 音效清单（合成器与播放器共用）
SFX_NAMES = ("purr", "tap", "chirp")
#: 主音量（迭代 11 轮：默认极低）
MASTER_VOLUME = 0.15


def _env_fade(t: float, dur: float, attack_s: float, release_s: float) -> float:
    """线性淡入 attack_s 秒 + 淡出 release_s 秒。"""
    return min(t / attack_s, 1.0) * min((dur - t) / release_s, 1.0)


def _sample_purr(t: float, dur: float) -> float:
    env = _env_fade(t, dur, 0.05, 0.08)
    am = 0.6 + 0.4 * math.sin(2 * math.pi * 25.0 * t)  # 25Hz 调制（呼噜的滚动感）
    return math.sin(2 * math.pi * 55.0 * t) * am * env


def _sample_tap(t: float, dur: float) -> float:
    env = math.exp(-t * 180.0)  # 快速指数衰减（爪垫落地感）
    return math.sin(2 * math.pi * 220.0 * t) * env


def _sample_chirp(t: float, dur: float) -> float:
    freq = 500.0 + (850.0 - 500.0) * (t / dur)  # 500→850Hz 上滑啁啾
    env = _env_fade(t, dur, 0.02, 0.04)
    return math.sin(2 * math.pi * freq * t) * env


#: name → (时长秒, 逐采样信号函数, 音量系数)
_SYNTH_SPECS: dict[str, tuple[float, Callable[[float, float], float], float]] = {
    "purr": (0.9, _sample_purr, 0.5),
    "tap": (0.02, _sample_tap, 0.35),
    "chirp": (0.14, _sample_chirp, 0.4),
}


def _synth(name: str) -> tuple[bytes, float]:
    """生成 16-bit mono PCM。返回 (bytes, 秒数)。"""
    if name not in _SYNTH_SPECS:
        raise ValueError(f"未知音效: {name}")
    dur, sample_fn, amp = _SYNTH_SPECS[name]
    n = int(SAMPLE_RATE * dur)
    out = bytearray()
    for i in range(n):
        t = i / SAMPLE_RATE
        v = sample_fn(t, dur)
        out += struct.pack("<h", int(v * 32767 * amp))
    return bytes(out), dur


def generate_placeholder_wavs(dir_path: Path = SFX_DIR) -> list[str]:
    """缺失的占位 WAV 自动生成（幂等；真实素材同名覆盖后零代码接入）。"""
    dir_path.mkdir(parents=True, exist_ok=True)
    made = []
    for name in SFX_NAMES:
        f = dir_path / f"{name}.wav"
        if not f.exists():
            pcm, dur = _synth(name)
            with wave.open(str(f), "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(SAMPLE_RATE)
                w.writeframes(pcm)
            made.append(name)
    return made


class Sfx:
    """音效播放器：懒加载 QSoundEffect（WAV），主音量统一控制。"""

    NAMES = SFX_NAMES

    def __init__(self, dir_path: Path = SFX_DIR, volume: float = MASTER_VOLUME) -> None:
        generate_placeholder_wavs(dir_path)
        self._dir = dir_path
        self._volume = volume
        self._muted = False
        self._effects: dict[str, QSoundEffect] = {}

    def _effect(self, name: str) -> QSoundEffect:
        if name not in self._effects:
            e = QSoundEffect()
            e.setSource(QUrl.fromLocalFile(str(self._dir / f"{name}.wav")))
            e.setVolume(self._volume)
            self._effects[name] = e
        return self._effects[name]

    def play(self, name: str) -> None:
        if self._muted:
            return
        if name not in self.NAMES:
            raise ValueError(f"未知音效: {name}")
        self._effect(name).play()

    def set_muted(self, muted: bool) -> None:
        self._muted = muted

    @property
    def muted(self) -> bool:
        return self._muted

    def purge_loop(self, name: str = "purr") -> None:
        """停止循环类音效（抚摸结束时呼噜停）。"""
        e = self._effects.get(name)
        if e is not None:
            e.stop()
