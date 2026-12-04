"""Assemble the feed prototype from rendered reels.

    python prototype/feed/build.py REEL.json [REEL.json ...] --out prototype/feed/dist

Each REEL.json is a small spec: {"job": "out/<job dir>", "topic": "...", "source_text": "path/to/source.md"
(optional, to re-check quotes), "quotes_from": "examples/x/storyboard.json" (optional, when the job's
storyboard predates source_quotes)}. Writes dist/feed.json, dist/reels/<id>.mp4 and copies index.html.
"""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from kb.schema import Storyboard
from kb.verify import verify

HERE = Path(__file__).resolve().parent
SCENE_PAD_SEC = 0.35  # keep in step with renderer/src/theme.ts


def build_reel(spec: dict, root: Path, out: Path) -> dict:
    job = root / spec["job"]
    sb = Storyboard.model_validate_json((job / "storyboard.json").read_text())
    if spec.get("quotes_from"):
        extra = Storyboard.model_validate_json((root / spec["quotes_from"]).read_text())
        by_id = {s.id: s.source_quotes for s in extra.scenes}
        for s in sb.scenes:
            s.source_quotes = s.source_quotes or by_id.get(s.id, [])
    checked = found = None
    if spec.get("source_text"):
        rep = verify(sb, Path(spec["source_text"]).read_text())
        checked, found = rep.quotes_checked, rep.quotes_found
    rid = spec.get("id") or job.name.split("-", 2)[-1][:48]
    shutil.copy(job / "reel.mp4", out / "reels" / f"{rid}.mp4")
    t, scenes = 0.0, []
    for s in sb.scenes:
        dur = (s.audio.durationSec if s.audio else 3.0) + SCENE_PAD_SEC
        scenes.append({"start": round(t, 2), "end": round(t + dur, 2), "template": s.template,
                       "narration": s.narration, "quotes": s.source_quotes})
        t += dur
    kicker = next((s.data.get("kicker") for s in sb.scenes if s.template == "title_hook"), None)
    return {
        "id": rid, "video": f"reels/{rid}.mp4", "title": sb.title, "topic": spec.get("topic") or kicker,
        "accent": (sb.theme.accent if sb.theme and sb.theme.accent else "#38BDF8"),
        "source": {"label": sb.source.label, "url": sb.source.url},
        "duration": round(t, 1), "checked": checked, "found": found, "scenes": scenes,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("specs", nargs="+")
    ap.add_argument("--out", default=str(HERE / "dist"))
    a = ap.parse_args()
    root = HERE.parents[1]
    out = Path(a.out)
    (out / "reels").mkdir(parents=True, exist_ok=True)
    reels = [build_reel(json.loads(Path(p).read_text()), root, out) for p in a.specs]
    (out / "feed.json").write_text(json.dumps({"reels": reels}, indent=1, ensure_ascii=False))
    shutil.copy(HERE / "index.html", out / "index.html")
    for r in reels:
        print(f"{r['id']}: {r['duration']}s, quotes {r['found']}/{r['checked']}")


if __name__ == "__main__":
    main()
