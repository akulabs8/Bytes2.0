"""Stage 6 - Render: hand the storyboard to the Remotion project and get an MP4."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

from .schema import Storyboard

REPO_ROOT = Path(__file__).resolve().parents[2]
RENDERER_DIR = REPO_ROOT / "renderer"

_HEADLESS_CANDIDATES = [
    "/opt/pw-browsers/chromium_headless_shell-1243/chrome-headless-shell-linux64/chrome-headless-shell",
]


class RenderError(RuntimeError):
    pass


def render(sb: Storyboard, job_dir: Path, out_file: Path, scale: float = 1.0) -> Path:
    if shutil.which("npx") is None:
        raise RenderError("Node.js/npx is required to render (install Node 18+).")
    if not (RENDERER_DIR / "node_modules").exists():
        raise RenderError(f"Run `npm install` in {RENDERER_DIR} first.")

    props = job_dir / "props.json"
    props.write_text(json.dumps({"storyboard": sb.model_dump(by_alias=True, exclude_none=True)}, indent=2))

    env = dict(os.environ)
    if "REMOTION_BROWSER_EXECUTABLE" not in env:
        for cand in _HEADLESS_CANDIDATES:
            if Path(cand).exists():
                env["REMOTION_BROWSER_EXECUTABLE"] = cand
                break

    cmd = [
        "npx", "remotion", "render", "src/index.ts", "Reel", str(out_file.resolve()),
        f"--props={props.resolve()}",
        f"--public-dir={job_dir.resolve()}",
        f"--scale={scale}",
        "--codec=h264",
        "--crf=20",
        "--log=error",
    ]
    proc = subprocess.run(cmd, cwd=RENDERER_DIR, env=env)
    if proc.returncode != 0 or not out_file.exists():
        raise RenderError(f"Remotion render failed (exit {proc.returncode}).")
    return out_file
