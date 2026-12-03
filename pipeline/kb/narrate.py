"""Stage 4b - Narrate (audio-first): synthesise each scene, measure it, time captions.

Scene length is driven by the real audio duration, so visuals never outrun
the voice. Default backend is Piper (local, free). Word timings are estimated
from spoken length within each scene - good enough for 4-word caption groups.
"""

from __future__ import annotations

import os
import wave
from pathlib import Path

from .pronounce import speakable
from .schema import Caption, SceneAudio, Storyboard

DEFAULT_VOICE = "en_US-ryan-high"
REPO_ROOT = Path(__file__).resolve().parents[2]
VOICE_DIR = Path(os.environ.get("KB_VOICE_DIR", REPO_ROOT / ".cache" / "piper"))


class NarrationError(RuntimeError):
    pass


def _load_voice(voice: str):
    try:
        from piper import PiperVoice
    except ImportError as e:  # pragma: no cover
        raise NarrationError("piper-tts is not installed: pip install piper-tts") from e
    model = VOICE_DIR / f"{voice}.onnx"
    if not model.exists():
        VOICE_DIR.mkdir(parents=True, exist_ok=True)
        from piper.download_voices import download_voice

        download_voice(voice, VOICE_DIR)
    return PiperVoice.load(model)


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


def narrate(sb: Storyboard, job_dir: Path, voice: str = DEFAULT_VOICE, pronunciations: dict[str, str] | None = None) -> Storyboard:
    """Writes job_dir/audio/<scene>.wav and fills scene.audio + scene.captions."""
    tts = _load_voice(voice)
    audio_dir = job_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    for scene in sb.scenes:
        out = audio_dir / f"{scene.id}.wav"
        with wave.open(str(out), "wb") as wav:
            tts.synthesize_wav(speakable(scene.narration, pronunciations), wav)
        dur = _wav_duration(out)
        scene.audio = SceneAudio(src=f"audio/{scene.id}.wav", durationSec=round(dur, 3))
        scene.captions = estimate_captions(scene.narration, dur, pronunciations)
    return sb
