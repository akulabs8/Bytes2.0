"""Stage 4b - Narrate (audio-first): synthesise each scene, measure it, time captions.

Scene length is driven by the real audio duration, so visuals never outrun the voice.

Voices are specs like "kokoro:af_heart", "chatterbox:expressive" or "piper:en_US-ryan-high".
So the feed doesn't sound monotonous, each reel gets a voice from VOICE_POOL, picked
deterministically from its series id (a series keeps one voice) or its title. Override with
the storyboard's `voice`, a scene's `voice`, --voice, or KB_VOICE.

* Kokoro (local, fast): voiced phrase by phrase with pauses sized by punctuation and a
  little pace drift, like a person reading. Caption timing is exact at phrase boundaries.
* Chatterbox (local, most expressive, needs its own venv with torch; see README): the
  whole scene is voiced in one go for natural prosody, run as one batch per reel.
* Piper: lightweight fallback.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import wave
import zlib
from pathlib import Path

from .pronounce import speakable
from .schema import Caption, SceneAudio, Storyboard

REPO_ROOT = Path(__file__).resolve().parents[2]
VOICE_DIR = Path(os.environ.get("KB_VOICE_DIR", REPO_ROOT / ".cache" / "piper"))
KOKORO_DIR = Path(os.environ.get("KB_KOKORO_DIR", REPO_ROOT / ".cache" / "kokoro"))
KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
# Your own voice: a 10-20 s clean recording at .cache/voices/<name>.wav becomes "chatterbox:<name>".
# Personal data: .cache/ is gitignored; never commit a voice sample.
MY_VOICES_DIR = Path(os.environ.get("KB_MY_VOICES_DIR", REPO_ROOT / ".cache" / "voices"))
CHATTERBOX_PY = Path(os.environ.get("KB_CHATTERBOX_PYTHON", REPO_ROOT / ".cache" / "cbx" / "bin" / "python"))

DEFAULT_VOICE = "en_US-ryan-high"  # Piper
KOKORO_SPEED = 1.0
# Chosen by ear (Dec 2026). Order matters only for the hash pick.
VOICE_POOL = ["chatterbox:expressive", "kokoro:af_heart", "kokoro:am_michael", "kokoro:bm_george"]
CHATTERBOX_PRESETS = {"expressive": (0.8, 0.35), "calm": (0.5, 0.5)}  # (exaggeration, cfg_weight)
CLONE_SETTINGS = (0.6, 0.4)  # a cloned voice: lively but still sounding like its owner
PAUSES = {"?": 0.42, ".": 0.36, "!": 0.36, ":": 0.26, ";": 0.26, ",": 0.13}  # seconds after each phrase


class NarrationError(RuntimeError):
    pass


# ---------- voice choice ----------


def kokoro_ready() -> bool:
    return (KOKORO_DIR / "kokoro-v1.0.onnx").exists() and (KOKORO_DIR / "voices-v1.0.bin").exists()


def chatterbox_ready() -> bool:
    return CHATTERBOX_PY.exists()


def normalize(spec: str) -> str:
    """'af_heart' -> 'kokoro:af_heart', 'en_US-ryan-high' -> 'piper:en_US-ryan-high'."""
    if ":" in spec:
        return spec
    if spec == "chatterbox" or spec in CHATTERBOX_PRESETS or (MY_VOICES_DIR / f"{spec}.wav").exists():
        return f"chatterbox:{'expressive' if spec == 'chatterbox' else spec}"
    return f"piper:{spec}" if "-" in spec else f"kokoro:{spec}"


def available(spec: str) -> bool:
    engine, name = normalize(spec).split(":", 1)
    if engine == "chatterbox" and name not in CHATTERBOX_PRESETS and not (MY_VOICES_DIR / f"{name}.wav").exists():
        return False  # a cloned voice whose sample isn't on this machine
    return {"kokoro": kokoro_ready, "chatterbox": chatterbox_ready}.get(engine, lambda: True)()


def pick_voice(sb: Storyboard, override: str | None = None) -> str:
    """The reel's voice: explicit choice first, else a stable pick from the pool."""
    want = override or sb.voice or os.environ.get("KB_VOICE")
    if want:
        return normalize(want)
    if os.environ.get("KB_TTS") == "piper":
        return f"piper:{DEFAULT_VOICE}"
    pool = [v for v in VOICE_POOL if available(v)]
    if sb.presenter and sb.presenter.voice and available(sb.presenter.voice):
        pool.insert(0, normalize(sb.presenter.voice))  # the presenter's own voice joins the rotation
    pool = pool or [f"piper:{DEFAULT_VOICE}"]
    key = sb.series.id if sb.series else sb.title
    return pool[zlib.crc32(key.encode()) % len(pool)]


# ---------- captions ----------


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


def sentences(text: str) -> list[str]:
    """Split narration into sentences (keeps punctuation); never returns empty pieces."""
    parts = re.split(r"(?<=[.!?;])\s+", text.strip())
    return [p for p in parts if p.strip()] or [text]


def phrases(text: str) -> list[str]:
    """Sentences, further split at commas, colons and ellipses: the units a reader breathes between."""
    parts = re.split(r"(?<=[.!?;:,…])\s+|(?<=\.\.\.)\s*", text.strip())
    return [p.strip() for p in parts if p and p.strip()] or [text]


def _pause_after(phrase: str) -> float:
    if phrase.endswith("...") or phrase.endswith("…"):
        return 0.5
    return PAUSES.get(phrase[-1:], 0.1)


# ---------- engines ----------


def _write_pcm(out: Path, samples, sr: int) -> None:
    import numpy as np

    pcm = (np.clip(samples, -1, 1) * 32767).astype("<i2")
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


_KOKORO = None


def _kokoro():
    global _KOKORO
    if _KOKORO is None:
        try:
            from kokoro_onnx import Kokoro
        except ImportError as e:  # pragma: no cover
            raise NarrationError("kokoro-onnx is not installed: pip install kokoro-onnx") from e
        if not kokoro_ready():
            raise NarrationError(f"Kokoro model files missing; download {KOKORO_URL}kokoro-v1.0.onnx and voices-v1.0.bin into {KOKORO_DIR}")
        _KOKORO = Kokoro(str(KOKORO_DIR / "kokoro-v1.0.onnx"), str(KOKORO_DIR / "voices-v1.0.bin"))
    return _KOKORO


def _kokoro_scene(narration: str, out: Path, voice: str, pronunciations: dict[str, str] | None, seed: int) -> list[Caption]:
    import numpy as np

    k = _kokoro()
    rng = np.random.default_rng(seed)
    chunks, caps, t, sr = [], [], 0.0, 24000
    for ph in phrases(narration):
        speed = KOKORO_SPEED * (1 + rng.uniform(-0.04, 0.04))  # people don't read at one fixed pace
        samples, sr = k.create(speakable(ph, pronunciations), voice=voice, speed=speed, lang="en-us")
        dur = len(samples) / sr
        for c in estimate_captions(ph, dur, pronunciations):
            caps.append(Caption(text=c.text, startSec=round(c.startSec + t, 3), endSec=round(c.endSec + t, 3)))
        gap = _pause_after(ph)
        chunks += [samples, np.zeros(int(gap * sr), dtype=samples.dtype)]
        t += dur + gap
    _write_pcm(out, np.concatenate(chunks[:-1]), sr)
    return caps


_VOICES: dict = {}


def _piper_scene(narration: str, out: Path, voice: str, pronunciations) -> None:
    if voice not in _VOICES:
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
    with wave.open(str(out), "wb") as wav:
        _VOICES[voice].synthesize_wav(speakable(narration, pronunciations), wav)


def _chatterbox_batch(jobs: list[dict]) -> None:
    """One worker process per batch, so the model loads once per reel."""
    if not chatterbox_ready():
        raise NarrationError(f"Chatterbox venv not found at {CHATTERBOX_PY}; see README (Voices) or set KB_CHATTERBOX_PYTHON")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(jobs, f)
    worker = Path(__file__).with_name("chatterbox_worker.py")
    res = subprocess.run([str(CHATTERBOX_PY), str(worker), f.name], capture_output=True, text=True,
                         env={**os.environ, "TQDM_DISABLE": "1"})
    os.unlink(f.name)
    if res.returncode != 0:
        raise NarrationError(f"Chatterbox failed: {res.stderr[-800:]}")


def _wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


# ---------- public API ----------


def _next_take(job_dir: Path, scene_id: str) -> Path:
    """A new file name per re-voice so browsers never play a stale cached take."""
    audio_dir = job_dir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    take = len(list(audio_dir.glob(f"{scene_id}-*.wav"))) + 1
    return audio_dir / f"{scene_id}-{take}.wav"


def narrate_scenes(scenes: list, job_dir: Path, voice: str, pronunciations: dict[str, str] | None = None) -> None:
    """Voice the given scenes (each may override the reel voice) and set audio + captions."""
    batch: list[tuple] = []
    for scene in scenes:
        spec = normalize(scene.voice or voice)
        engine, name = spec.split(":", 1)
        out = _next_take(job_dir, scene.id)
        seed = zlib.crc32(scene.narration.encode())
        if engine == "chatterbox":
            job = {"text": speakable(scene.narration, pronunciations), "out": str(out.resolve()), "seed": seed % 2**31}
            if name in CHATTERBOX_PRESETS:
                job["exaggeration"], job["cfg"] = CHATTERBOX_PRESETS[name]
            else:  # a cloned voice
                sample = MY_VOICES_DIR / f"{name}.wav"
                if not sample.exists():
                    raise NarrationError(f"No voice sample for '{name}': record 10-20 s of clean speech to {sample}")
                job["exaggeration"], job["cfg"] = CLONE_SETTINGS
                job["audio_prompt"] = str(sample.resolve())
            batch.append((scene, out, job))
            continue
        if engine == "kokoro":
            caps = _kokoro_scene(scene.narration, out, name, pronunciations, seed)
        else:
            _piper_scene(scene.narration, out, name, pronunciations)
            caps = None
        dur = _wav_duration(out)
        scene.audio = SceneAudio(src=f"audio/{out.name}", durationSec=round(dur, 3))
        scene.captions = caps or estimate_captions(scene.narration, dur, pronunciations)
    if batch:
        _chatterbox_batch([j for _, _, j in batch])
        for scene, out, _ in batch:
            dur = _wav_duration(out)
            scene.audio = SceneAudio(src=f"audio/{out.name}", durationSec=round(dur, 3))
            scene.captions = estimate_captions(scene.narration, dur, pronunciations)


def narrate_scene(scene, job_dir: Path, voice: str, pronunciations: dict[str, str] | None = None) -> None:
    narrate_scenes([scene], job_dir, voice, pronunciations)


def keep_presenter(sb: Storyboard) -> None:
    """A presenter with their own voice only appears in reels spoken in that voice."""
    p = sb.presenter
    if p and p.voice and sb.voice and normalize(p.voice) != normalize(sb.voice):
        sb.presenter = None


def narrate(sb: Storyboard, job_dir: Path, voice: str | None = None, pronunciations: dict[str, str] | None = None) -> Storyboard:
    """Voices every scene, fills scene.audio + scene.captions, and records the reel's voice."""
    sb.voice = pick_voice(sb, voice)
    keep_presenter(sb)
    narrate_scenes(sb.scenes, job_dir, sb.voice, pronunciations)
    return sb
