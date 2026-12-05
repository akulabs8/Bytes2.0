"""Stage 6 - Render: hand the storyboard to the Remotion project and get an MP4."""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

from .schema import Storyboard

REPO_ROOT = Path(__file__).resolve().parents[2]
RENDERER_DIR = REPO_ROOT / "renderer"

_HEADLESS_CANDIDATES = [
    "/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell",
]
_PROGRESS = re.compile(r"(Rendered|Encoded) (\d+)/(\d+)")

# progress(phase, done, total) where phase is "render" or "encode"
ProgressFn = Callable[[str, int, int], None]


class RenderError(RuntimeError):
    pass


def default_concurrency() -> int:
    return max(1, (os.cpu_count() or 2) // 2)


def _env() -> dict:
    env = dict(os.environ)
    if "REMOTION_BROWSER_EXECUTABLE" not in env:
        for cand in _HEADLESS_CANDIDATES:
            if Path(cand).exists():
                env["REMOTION_BROWSER_EXECUTABLE"] = cand
                break
    return env


def reel_seconds(sb: Storyboard) -> float:
    """Total length as the renderer lays it out (keep SCENE_PAD_SEC in step with renderer/src/theme.ts)."""
    from .appstore import timeline

    return timeline(sb)[1]


def poster(job_dir: Path, out_file: Path, frame: int = 45, scale: float = 0.5) -> Path:
    """A JPEG still of the reel (default: the hook, ~1.5s in) for feed thumbnails. Needs a prior render's props.json."""
    props = job_dir / "props.json"
    if not props.exists():
        raise RenderError("Render the reel before making a poster")
    cmd = [
        "npx", "remotion", "still", "src/index.ts", "Reel", str(out_file.resolve()),
        f"--props={props.resolve()}", f"--public-dir={job_dir.resolve()}",
        f"--frame={frame}", f"--scale={scale}", "--image-format=jpeg", "--log=error",
    ]
    res = subprocess.run(cmd, cwd=RENDERER_DIR, env=_env(), capture_output=True, text=True)
    if res.returncode != 0 or not out_file.exists():
        raise RenderError(f"Poster failed: {(res.stderr or res.stdout)[-500:]}")
    return out_file


def render(
    sb: Storyboard,
    job_dir: Path,
    out_file: Path,
    scale: float = 1.0,
    concurrency: int | None = None,
    progress: ProgressFn | None = None,
) -> Path:
    if shutil.which("npx") is None:
        raise RenderError("Node.js/npx is required to render (install Node 18+).")
    if not (RENDERER_DIR / "node_modules").exists():
        raise RenderError(f"Run `npm install` in {RENDERER_DIR} first.")

    props = job_dir / "props.json"
    props.write_text(json.dumps({"storyboard": sb.model_dump(by_alias=True, exclude_none=True)}, indent=2))

    env = _env()

    cmd = [
        "npx", "remotion", "render", "src/index.ts", "Reel", str(out_file.resolve()),
        f"--props={props.resolve()}",
        f"--public-dir={job_dir.resolve()}",
        f"--scale={scale}",
        f"--concurrency={concurrency or default_concurrency()}",
        "--codec=h264",
        "--crf=20",
    ]
    proc = subprocess.Popen(
        cmd, cwd=RENDERER_DIR, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1
    )
    tail: list[str] = []
    assert proc.stdout is not None
    buf = ""
    while True:
        ch = proc.stdout.read(1)
        if not ch:
            break
        if ch not in "\r\n":
            buf += ch
            continue
        line, buf = buf.strip(), ""
        if not line:
            continue
        m = _PROGRESS.search(line)
        if m and progress:
            progress("render" if m.group(1) == "Rendered" else "encode", int(m.group(2)), int(m.group(3)))
        elif not m:
            tail = (tail + [line])[-20:]
    code = proc.wait()
    if code != 0 or not out_file.exists():
        raise RenderError(f"Remotion render failed (exit {code}):\n" + "\n".join(tail[-8:]))
    return out_file
