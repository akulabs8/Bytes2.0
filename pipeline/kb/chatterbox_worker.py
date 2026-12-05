"""Chatterbox TTS worker. Runs in its own venv (it needs torch), not the kb venv.

    <chatterbox python> chatterbox_worker.py jobs.json

jobs.json: [{"text": str, "out": "/abs/path.wav", "exaggeration": float, "cfg": float, "seed": int,
             "audio_prompt": "/abs/voice-sample.wav" (optional: clone this speaker)}, ...]
The model loads once for the whole batch. Prints one line per finished file. Uses no kb imports.
"""

import json
import os
import sys

os.environ.setdefault("TQDM_DISABLE", "1")

import wave  # noqa: E402

import numpy as np  # noqa: E402
import torch  # noqa: E402
from chatterbox.tts import ChatterboxTTS  # noqa: E402


def main() -> None:
    jobs = json.load(open(sys.argv[1]))
    device = "cuda" if torch.cuda.is_available() else ("mps" if torch.backends.mps.is_available() else "cpu")
    model = ChatterboxTTS.from_pretrained(device=device)
    for j in jobs:
        torch.manual_seed(j.get("seed", 7))
        kw = {"audio_prompt_path": j["audio_prompt"]} if j.get("audio_prompt") else {}
        wav = model.generate(j["text"], exaggeration=j.get("exaggeration", 0.5), cfg_weight=j.get("cfg", 0.5), **kw)
        pcm = (np.clip(wav.squeeze().cpu().numpy(), -1, 1) * 32767).astype("<i2")  # 16-bit PCM, readable by `wave`
        with wave.open(j["out"], "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(model.sr)
            w.writeframes(pcm.tobytes())
        print(f"ok {j['out']} {wav.shape[-1] / model.sr:.2f}", flush=True)


if __name__ == "__main__":
    main()
