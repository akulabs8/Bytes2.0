"""Stage 4b - Narrate (audio-first): synthesise each scene, measure it, time captions.

Scene length is driven by the real audio duration, so visuals never outrun
the voice. Two local, free backends:

* Kokoro (default when its model files are in .cache/kokoro): far more natural.
  Each sentence is voiced separately, so caption timing is exact at sentence
  boundaries and estimated only for words within a sentence.
* Piper: lighter fallback; word timings are estimated across the whole scene.

Choose with KB_TTS=kokoro|piper and KB_VOICE=<voice id>.
"""

from __future__ import annotations

import os
import wave
from pathlib import Path

from .pronounce import speakable
from .schema import Caption, SceneAudio, Storyboard

import re

DEFAULT_VOICE = "en_US-ryan-high"  # Piper
KOKORO_VOICE = "am_michael"
KOKORO_SPEED = 1.1
REPO_ROOT = Path(__file__).resolve().parents[2]
VOICE_DIR = Path(os.environ.get("KB_VOICE_DIR", REPO_ROOT / ".cache" / "piper"))
KOKORO_DIR = Path(os.environ.get("KB_KOKORO_DIR", REPO_ROOT / ".cache" / "kokoro"))
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
SENTENCE_GAP_SEC = 0.12


class NarrationError(RuntimeError):
    pass


_VOICES: dict = {}


def _load_voice(voice: str):
    if voice in _VOICES:
        return _VOICES[voice]
    try:
        from piper import PiperVoice
    except ImportError as e:  # pragma: no cover
        raise NarrationError("piper-tts is not installed: pip install piper-tts") from e
    model = VOICE_DIR / f"{voice}.onnx"
    if not model.exists():
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        from piper.download_voices import download_voice

        download_voice(voice, VOICE_DIR)
    _VOICES[voice] = PiperVoice.load(model)
    return _VOICES[voice]


def backend() -> str:
    want = os.environ.get("KB_TTS")
    if want:
        return want
    return "kokoro" if (KOKORO_DIR / "kokoro-v1.0.onnx").exists() else "piper"


_KOKORO = None


def _kokoro():
    global _KOKORO
    if _KOKORO is None:
        try:
            from kokoro_onnx import Kokoro
        except ImportError as e:  # pragma: no cover
            raise NarrationError("kokoro-onnx is not installed: pip install kokoro-onnx") from e
        model, voices = KOKORO_DIR / "kokoro-v1.0.onnx", KOKORO_DIR / "voices-v1.0.bin"
        if not (model.exists() and voices.exists()):
            raise NarrationError(f"Kokoro model files missing; download {KOKORO_URL}kokoro-v1.0.onnx and voices-v1.0.bin into {KOKORO_DIR}")
        _KOKORO = Kokoro(str(model), str(voices))
    return _KOKORO


def sentences(text: str) -> list[str]:
    """Split narration into sentences (keeps punctuation); never returns empty pieces."""
    parts = re.split(r"(?<=[.!?;])\s+", text.strip())
    return [p for p in parts if p.strip()] or [text]


def _kokoro_scene(narration: str, out: Path, voice: str, pronunciations: dict[str, str] | None) -> list[Caption]:
    import numpy as np

    k = _kokoro()
    chunks, caps, t, sr = [], [], 0.0, 24000
    for sent in sentences(narration):
        samples, sr = k.create(speakable(sent, pronunciations), voice=voice, speed=KOKORO_SPEED, lang="en-us")
        dur = len(samples) / sr
        for c in estimate_captions(sent, dur, pronunciations):
            caps.append(Caption(text=c.text, startSec=round(c.startSec + t, 3), endSec=round(c.endSec + t, 3)))
        chunks += [samples, np.zeros(int(SENTENCE_GAP_SEC * sr), dtype=samples.dtype)]
        t += dur + SENTENCE_GAP_SEC
    audio = np.concatenate(chunks[:-1])
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())
    return caps


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


def estimate_captions(narration: str, duration: float, pronunciations: dict[str, str] | None = None) -> list[Caption]:
    words = narration.split()
    # Weight each displayed word by how long it takes to say (e.g. "kubectl" -> "cube control").
    weights = [len(speakable(w, pronunciations)) + 2 + (4 if w[-1:] in ",.;:?!" else 0) for w in words]
    total = sum(weights) or 1
    t, caps = 0.0, []
    for w, wt in zip(words, weights):
        d = duration * wt / total
        caps.append(Caption(text=w, startSec=round(t, 3), endSec=round(t + d, 3)))
        t += d
    return caps


def narrate_scene(scene, job_dir: Path, voice: str | None = None, pronunciations: dict[str, str] | None = None) -> None:
    """Synthesise one scene into job_dir/audio/<id>-<n>.wav and set its audio + captions.

    The file name changes on every re-voice so browsers never play a stale cached take.
    """
    audio_dir = job_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    take = len(list(audio_dir.glob(f"{scene.id}-*.wav"))) + 1
    out = audio_dir / f"{scene.id}-{take}.wav"
    voice = voice or os.environ.get("KB_VOICE")
    if backend() == "kokoro":
        caps = _kokoro_scene(scene.narration, out, voice if voice and "_" in voice and "-" not in voice else KOKORO_VOICE, pronunciations)
        dur = _wav_duration(out)
    else:
        tts = _load_voice(voice or DEFAULT_VOICE)
        with wave.open(str(out), "wb") as wav:
            tts.synthesize_wav(speakable(scene.narration, pronunciations), wav)
        dur = _wav_duration(out)
        caps = estimate_captions(scene.narration, dur, pronunciations)
    scene.audio = SceneAudio(src=f"audio/{out.name}", durationSec=round(dur, 3))
    scene.captions = caps


def narrate(sb: Storyboard, job_dir: Path, voice: str | None = None, pronunciations: dict[str, str] | None = None) -> Storyboard:
    """Voices every scene and fills scene.audio + scene.captions."""
    for scene in sb.scenes:
        narrate_scene(scene, job_dir, voice, pronunciations)
    return sb
