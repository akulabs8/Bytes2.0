"""A quiet background bed, synthesised from scratch (no samples, so no licence to track).

A slow four-chord pad with a soft pluck arpeggio and a muffled pulse. The renderer
ducks it under the voice (renderer/src/Reel.tsx, musicVolume).
"""

from __future__ import annotations

import wave
from pathlib import Path

import numpy as np

SR = 44100
BPM = 84
# A minor - F - C - G, as MIDI notes (root, third, fifth, octave)
CHORDS = [(57, 60, 64, 69), (53, 57, 60, 65), (48, 52, 55, 60), (55, 59, 62, 67)]


def _hz(m: int) -> float:
    return 440.0 * 2 ** ((m - 69) / 12)


def _lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    a = np.exp(-2 * np.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i, v in enumerate(x):  # one-pole; fine for a few minutes of audio
        acc = (1 - a) * v + a * acc
        y[i] = acc
    return y


def bed(duration: float, seed: int = 7) -> np.ndarray:
    rng = np.random.default_rng(seed)
    n = int((duration + 1) * SR)
    t = np.arange(n) / SR
    beat = 60 / BPM
    bar = beat * 4
    out = np.zeros(n)

    # Pad: detuned sines per chord tone, crossfading every two bars.
    span = bar * 2
    for k in range(int(duration / span) + 2):
        notes = CHORDS[k % len(CHORDS)]
        s0 = k * span
        env = np.clip(1 - np.abs((t - s0 - span / 2) / (span * 0.62)), 0, 1) ** 1.5
        mask = env > 0
        for m in notes:
            for det in (-0.12, 0.12):
                out[mask] += 0.05 * env[mask] * np.sin(2 * np.pi * _hz(m - 12) * (1 + det / 100) * t[mask])

    # Pluck arpeggio on eighth notes.
    step = beat / 2
    for j in range(int(duration / step)):
        notes = CHORDS[int(j * step / span) % len(CHORDS)]
        m = notes[[0, 2, 1, 3, 2, 1, 3, 2][j % 8]] + 12
        s = int(j * step * SR)
        L = int(1.2 * SR)
        seg = np.arange(min(L, n - s)) / SR
        if seg.size == 0:
            break
        v = 0.035 * (0.8 + 0.4 * rng.random())
        out[s : s + seg.size] += v * np.exp(-seg * 4.5) * (np.sin(2 * np.pi * _hz(m) * seg) + 0.3 * np.sin(4 * np.pi * _hz(m) * seg))

    # Soft pulse on beats 1 and 3.
    for j in range(int(duration / (beat * 2))):
        s = int(j * beat * 2 * SR)
        seg = np.arange(min(int(0.3 * SR), n - s)) / SR
        out[s : s + seg.size] += 0.09 * np.exp(-seg * 14) * np.sin(2 * np.pi * (55 + 60 * np.exp(-seg * 30)) * seg)

    out = _lowpass(out, 2400)
    out = out[: int(duration * SR)]
    return out / (np.max(np.abs(out)) + 1e-9) * 0.8


def write_bed(path: Path, duration: float, seed: int = 7) -> Path:
    x = bed(duration, seed)
    pcm = (x * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path
