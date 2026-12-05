"""Publish finished reels to the KnowledgeBytes mobile app (Supabase storage + `reels` table).

Needs, in the environment or the gitignored .env:
  SUPABASE_URL               e.g. https://<project>.supabase.co
  SUPABASE_SERVICE_ROLE_KEY  write access; stays on this machine (the app only ever has the anon key)

The table and bucket are created by supabase/reels.sql in the app repo. Uses only the standard
library for HTTP, like publish.py.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Callable, Optional

from .publish import PublishError, _http
from .schema import Storyboard

BUCKET = "reels"
SCENE_PAD_SEC = 0.35  # keep in step with renderer/src/theme.ts


def configured() -> bool:
    return bool(os.environ.get("SUPABASE_URL") and os.environ.get("SUPABASE_SERVICE_ROLE_KEY"))


def _cfg() -> tuple[str, str]:
    url = os.environ.get("SUPABASE_URL", "").rstrip("/")
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
    if not url or not key:
        raise PublishError("Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY (in .env) to publish to the app")
    return url, key


def _auth(key: str) -> dict:
    """Legacy service_role keys are JWTs and also go in Authorization; new sb_secret_ keys (and a key
    injected by a proxy) go in apikey alone, which Supabase's gateway accepts on its own."""
    return {"apikey": key, **({"authorization": f"Bearer {key}"} if key.startswith("eyJ") else {})}


def slug(text: str, max_len: int = 48) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return s[:max_len].rstrip("-") or "reel"


def timeline(sb: Storyboard) -> tuple[list[dict], float]:
    """Scene start/end times as the renderer lays them out, with narration and quotes."""
    t, scenes = 0.0, []
    for s in sb.scenes:
        dur = (s.audio.durationSec if s.audio else 3.0) + SCENE_PAD_SEC
        scenes.append({"start": round(t, 2), "end": round(t + dur, 2), "narration": s.narration, "quotes": s.source_quotes})
        t += dur
    return scenes, round(t, 1)


def kicker(sb: Storyboard) -> Optional[str]:
    return next((s.data.get("kicker") for s in sb.scenes if s.template == "title_hook" and s.data.get("kicker")), None)


def record(sb: Storyboard, rid: str, *, topic: Optional[str] = None, checked: Optional[int] = None,
           found: Optional[int] = None, poster: bool = False, published: bool = True) -> dict:
    scenes, duration = timeline(sb)
    row = {
        "id": rid,
        "title": sb.title,
        "topic": topic or kicker(sb),
        "source_label": sb.source.label,
        "source_url": sb.source.url,
        "accent": (sb.theme.accent if sb.theme and sb.theme.accent else "#38BDF8"),
        "duration_sec": duration,
        "video_path": f"{rid}/reel.mp4",
        "poster_path": f"{rid}/poster.jpg" if poster else None,
        "scenes": scenes,
        "quotes_checked": checked,
        "quotes_found": found,
        "published": published,
    }
    if sb.series:  # columns from supabase/reels.sql section 1b; omitted otherwise so older tables still accept the row
        row.update(series_id=sb.series.id, series_title=sb.series.title, series_part=sb.series.part, series_total=sb.series.total)
    return row


def _upload(url: str, key: str, path: str, data: bytes, mime: str, http: Callable) -> None:
    http("POST", f"{url}/storage/v1/object/{BUCKET}/{path}", data=data, headers={
        **_auth(key), "content-type": mime,
        "x-upsert": "true", "cache-control": "max-age=3600",
    }, timeout=900)


def publish(job_dir: Path, sb: Storyboard, *, rid: Optional[str] = None, topic: Optional[str] = None,
            checked: Optional[int] = None, found: Optional[int] = None, make_poster: bool = True,
            published: bool = True, http: Callable = _http, log: Callable[[str], None] = lambda m: None) -> dict:
    """Upload reel.mp4 (+ a poster) and upsert the row. Re-publishing the same id replaces it.

    published=False uploads a draft: stored, but hidden from the app until `published` is set true."""
    url, key = _cfg()
    mp4 = job_dir / "reel.mp4"
    if not mp4.exists():
        raise PublishError("Export the MP4 first")
    rid = rid or slug(sb.title)

    poster_file = job_dir / "poster.jpg"
    if make_poster and not poster_file.exists():
        try:
            from .render import poster

            poster(job_dir, poster_file)
        except Exception as e:  # a missing poster is not worth failing the publish
            log(f"poster skipped: {e}")
    has_poster = poster_file.exists()

    log(f"uploading video ({mp4.stat().st_size / 1e6:.1f} MB)")
    _upload(url, key, f"{rid}/reel.mp4", mp4.read_bytes(), "video/mp4", http)
    if has_poster:
        _upload(url, key, f"{rid}/poster.jpg", poster_file.read_bytes(), "image/jpeg", http)

    row = record(sb, rid, topic=topic, checked=checked, found=found, poster=has_poster, published=published)
    http("POST", f"{url}/rest/v1/reels", params={"on_conflict": "id"}, data=json.dumps(row).encode(), headers={
        **_auth(key), "content-type": "application/json",
        "prefer": "resolution=merge-duplicates,return=minimal",
    })
    log(f"{'published' if published else 'uploaded draft'} {rid}")
    return {"id": rid, "url": f"{url}/storage/v1/object/public/{BUCKET}/{rid}/reel.mp4"}
