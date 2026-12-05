"""KnowledgeBytes Studio backend: the kb pipeline behind a small HTTP API.

  POST /api/jobs                    start a job from a source (or a ready storyboard)
  GET  /api/jobs/{id}               status, stage log, stats, verify report, storyboard
  PUT  /api/jobs/{id}/storyboard    save edits; scenes whose narration changed are re-voiced
  POST /api/jobs/{id}/render        export the MP4 (progress reported via GET)
  GET  /api/jobs/{id}/files/...     audio and the finished reel
  GET  /api/samples/{name}          bundled example storyboards
  GET  /api/publish/status          which platforms are set up / connected
  GET  /api/publish/youtube/connect one-time Google consent (callback stores a refresh token)
  POST /api/jobs/{id}/publish       post the exported MP4 to YouTube Shorts and/or Instagram Reels

Jobs run in background threads and live in memory (their files stay in out/).
This is a single-user local server for demos and done-for-you work, not a multi-tenant service.
"""

from __future__ import annotations

import json
import os
import threading
import time
import traceback
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import appstore, publish
from .schema import Source, Storyboard, Theme

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT / "out"
WEB_DIST = REPO_ROOT / "renderer" / "web-dist"
SAMPLES = {"consistent-hashing": REPO_ROOT / "examples" / "consistent-hashing" / "storyboard.json"}

STAGES = ["ingest", "direct", "verify", "narrate", "ready"]


@dataclass
class Job:
    id: str
    dir: Path
    status: str = "running"  # running | ready | rendering | done | error
    stage: str = "ingest"
    log: list[dict] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    verify: dict = field(default_factory=dict)
    storyboard: Optional[Storyboard] = None
    source_text: Optional[str] = None
    error: Optional[str] = None
    render: dict = field(default_factory=dict)
    publish: dict = field(default_factory=dict)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def say(self, stage: str, msg: str) -> None:
        self.stage = stage
        self.log.append({"t": round(time.time(), 2), "stage": stage, "msg": msg})

    def public(self) -> dict:
        return {
            "id": self.id,
            "status": self.status,
            "stage": self.stage,
            "stages": STAGES,
            "log": self.log,
            "stats": self.stats,
            "verify": self.verify,
            "error": self.error,
            "render": self.render,
            "publish": self.publish,
            "copy": publish.default_copy(self.storyboard) if self.storyboard else None,
            "storyboard": self.storyboard.model_dump(by_alias=True, exclude_none=True) if self.storyboard else None,
        }


JOBS: dict[str, Job] = {}
app = FastAPI(title="KnowledgeBytes Studio")


class CreateJob(BaseModel):
    source: Optional[str] = None  # URL, file path or raw text
    storyboard: Optional[dict] = None  # skip the Claude step with a ready storyboard
    focus: Optional[str] = None
    accent: Optional[str] = None
    watermark: bool = False
    label: Optional[str] = None
    source_url: Optional[str] = None
    voice: Optional[str] = None  # e.g. "kokoro:af_heart"; empty = picked from the pool
    presenter: bool = True  # add the cartoon teacher from presenter.json, if one is set up


def _new_job() -> Job:
    jid = uuid.uuid4().hex[:10]
    d = OUT_DIR / f"{time.strftime('%Y%m%d-%H%M%S')}-studio-{jid}"
    d.mkdir(parents=True, exist_ok=True)
    job = Job(id=jid, dir=d)
    JOBS[jid] = job
    return job


def _save(job: Job) -> None:
    if job.storyboard:
        (job.dir / "storyboard.json").write_text(job.storyboard.model_dump_json(indent=2, by_alias=True, exclude_none=True))


def _run_verify(job: Job) -> None:
    from .verify import verify

    r = verify(job.storyboard, job.source_text)
    job.verify = {"checked": r.quotes_checked, "found": r.quotes_found, "issues": r.issues}


def _pipeline(job: Job, req: CreateJob) -> None:
    from .narrate import keep_presenter, narrate_scene, narrate_scenes, pick_voice

    try:
        theme = Theme(accent=req.accent or None, watermark=req.watermark or None)
        if req.storyboard is not None:
            job.say("ingest", "Using a ready-made storyboard (no Claude call)")
            sb = Storyboard.model_validate(req.storyboard)
            if req.accent or req.watermark:
                sb.theme = theme
            job.say("direct", f"Storyboard: '{sb.title}', {len(sb.scenes)} scenes")
        else:
            from .director import direct
            from .ingest import ingest
            from .schema import to_storyboard

            job.say("ingest", "Fetching and cleaning the source…")
            doc = ingest(req.source or "")
            if req.label:
                doc.label = req.label
            if req.source_url:
                doc.url = req.source_url
            job.source_text = doc.text
            (job.dir / "source.md").write_text(doc.text)
            job.say("ingest", f"Read {len(doc.text):,} characters from {doc.label}")

            job.say("direct", "Claude is choosing a concept and writing the storyboard…")
            t = time.time()
            draft = direct(doc, focus=req.focus, stats=job.stats)
            job.stats["direct_sec"] = round(time.time() - t, 1)
            job.say(
                "direct",
                f"'{draft.title}': {len(draft.scenes)} scenes · {job.stats['input_tokens']:,} in / "
                f"{job.stats['output_tokens']:,} out tokens · ~${job.stats['usd']:.3f}",
            )
            sb = to_storyboard(draft, Source(label=doc.label, url=doc.url), theme if (req.accent or req.watermark) else None)

        if req.voice:
            sb.voice = req.voice
        if req.presenter and sb.presenter is None:
            from .cli import load_presenter, stage_presenter

            sb.presenter = load_presenter(None)
            stage_presenter(sb, job.dir)
        elif not req.presenter:
            sb.presenter = None
        job.storyboard = sb
        job.say("verify", "Checking every quote against the source…")
        _run_verify(job)
        if job.source_text is not None:
            job.say("verify", f"{job.verify['found']}/{job.verify['checked']} source quotes found verbatim")
        else:
            job.say("verify", "No source attached; checked animation cues only")

        sb.voice = pick_voice(sb)
        keep_presenter(sb)
        job.say("narrate", f"Recording the voiceover ({sb.voice})…")
        if sb.voice.startswith("chatterbox"):
            narrate_scenes(sb.scenes, job.dir, sb.voice)  # one batch: the model loads once
        else:
            for i, scene in enumerate(sb.scenes, 1):
                narrate_scene(scene, job.dir, sb.voice)
                job.say("narrate", f"Scene {i}/{len(sb.scenes)} voiced ({scene.audio.durationSec:.1f}s)")
        total = sum(s.audio.durationSec for s in sb.scenes)
        job.stats["audio_sec"] = round(total, 1)
        _music(job)
        _save(job)
        job.say("ready", f"Ready to preview: {total:.0f}s reel")
        job.status = "ready"
    except Exception as e:  # report any pipeline failure to the UI
        job.error = f"{type(e).__name__}: {e}"
        if type(e).__name__ == "AuthenticationError":
            job.error += (
                " | Claude rejected the credentials. Stop kb serve, unset ANTHROPIC_AUTH_TOKEN, "
                "set a valid ANTHROPIC_API_KEY (or run `ant auth login` again), then restart kb serve."
            )
        job.status = "error"
        job.say(job.stage, f"Failed: {e}")
        traceback.print_exc()


def _music(job: Job) -> None:
    """(Re)build the background bed to the reel's current length; KB_MUSIC=0 turns it off."""
    if os.environ.get("KB_MUSIC", "1") == "0" or job.storyboard is None:
        return
    from .cli import add_music

    add_music(job.storyboard, job.dir)


def _get(jid: str) -> Job:
    job = JOBS.get(jid)
    if not job:
        raise HTTPException(404, "Unknown job")
    return job


@app.post("/api/jobs")
def create_job(req: CreateJob):
    if not req.source and req.storyboard is None:
        raise HTTPException(400, "Give a source (URL or text) or a storyboard")
    job = _new_job()
    threading.Thread(target=_pipeline, args=(job, req), daemon=True).start()
    return {"id": job.id}


@app.get("/api/voices")
def voices() -> dict:
    """Voices this machine can speak with, and whether a presenter is set up."""
    from .cli import PRESENTER_FILE
    from .narrate import MY_VOICES_DIR, VOICE_POOL, available

    mine = sorted(f"chatterbox:{p.stem}" for p in MY_VOICES_DIR.glob("*.wav")) if MY_VOICES_DIR.exists() else []
    return {
        "pool": [v for v in VOICE_POOL if available(v)],
        "mine": mine if available("chatterbox:expressive") else [],
        "presenter": PRESENTER_FILE.exists(),
    }


@app.get("/api/jobs/{jid}")
def get_job(jid: str):
    return _get(jid).public()


@app.put("/api/jobs/{jid}/storyboard")
def update_storyboard(jid: str, body: dict):
    from .narrate import narrate_scene, narrate_scenes, pick_voice

    job = _get(jid)
    if job.storyboard is None or job.status in ("running", "rendering"):
        raise HTTPException(409, "Job is busy")
    new = Storyboard.model_validate(body)
    old = {s.id: s for s in job.storyboard.scenes}
    new.voice = pick_voice(new) if new.voice is None else new.voice
    voice_changed = new.voice != job.storyboard.voice
    with job.lock:
        todo = []
        for scene in new.scenes:
            prev = old.get(scene.id)
            if voice_changed or prev is None or prev.narration.strip() != scene.narration.strip() or prev.audio is None or prev.voice != scene.voice:
                todo.append(scene)
            else:
                scene.audio, scene.captions = prev.audio, prev.captions
        narrate_scenes(todo, job.dir, new.voice)
        revoiced = [s.id for s in todo]
        job.storyboard = new
        if revoiced or not (new.theme and new.theme.music):
            _music(job)  # length changed, or the edit dropped the bed
        _run_verify(job)
        _save(job)
        job.render = {}
        job.publish = {}
        job.status = "ready"
    if revoiced:
        job.say("narrate", f"Re-voiced {', '.join(revoiced)} after edits")
    return job.public()


def _render(job: Job) -> None:
    from .render import render

    def progress(phase: str, done: int, total: int) -> None:
        job.render.update(phase=phase, done=done, total=total)

    try:
        t = time.time()
        render(job.storyboard, job.dir, job.dir / "reel.mp4", progress=progress)
        job.render.update(phase="done", seconds=round(time.time() - t), url=f"/api/jobs/{job.id}/files/reel.mp4?t={int(time.time())}")
        job.say("ready", f"MP4 exported in {job.render['seconds']}s")
        job.status = "done"
    except Exception as e:
        job.render.update(phase="error", error=str(e))
        job.status = "ready"
        job.say("ready", f"Export failed: {e}")


@app.post("/api/jobs/{jid}/render")
def start_render(jid: str):
    job = _get(jid)
    if job.storyboard is None or job.status == "running":
        raise HTTPException(409, "Storyboard not ready")
    if job.status == "rendering":
        return job.public()
    job.status = "rendering"
    job.render = {"phase": "starting", "done": 0, "total": 0}
    job.publish = {}
    threading.Thread(target=_render, args=(job,), daemon=True).start()
    return job.public()


@app.get("/api/jobs/{jid}/files/{path:path}")
def job_file(jid: str, path: str):
    job = _get(jid)
    f = (job.dir / path).resolve()
    if job.dir.resolve() not in f.parents or not f.is_file():
        raise HTTPException(404, "Not found")
    return FileResponse(f)


# ---------------------------------------------------------------- publishing

_OAUTH_STATES: set[str] = set()


def _yt_redirect(request: Request) -> str:
    # Must match the redirect URI registered on the Google OAuth client exactly.
    port = request.url.port or 8000
    return os.environ.get("YOUTUBE_REDIRECT_URI", f"http://127.0.0.1:{port}/api/publish/youtube/callback")


@app.get("/api/publish/status")
def publish_status():
    yt = publish.yt_connected()
    ig: dict = {"configured": publish.ig_configured()}
    if ig["configured"]:
        try:
            ig["username"] = publish.ig_account()["username"]
        except Exception as e:
            ig["error"] = str(e)
    return {
        "app": {"configured": appstore.configured()},
        "youtube": {"configured": publish.yt_configured(), "connected": bool(yt), "channel": (yt or {}).get("channel")},
        "instagram": ig,
    }


@app.get("/api/publish/youtube/connect")
def youtube_connect(request: Request):
    if not publish.yt_configured():
        raise HTTPException(400, "Set YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET, then restart kb serve")
    url, state = publish.yt_auth_url(_yt_redirect(request))
    _OAUTH_STATES.add(state)
    return RedirectResponse(url)


@app.get("/api/publish/youtube/callback", name="youtube_callback")
def youtube_callback(request: Request, code: str = "", state: str = "", error: str = ""):
    if error or state not in _OAUTH_STATES:
        msg = error or "Login expired or came from elsewhere; try Connect again"
        return HTMLResponse(f"<p>YouTube not connected: {msg}</p>", status_code=400)
    _OAUTH_STATES.discard(state)
    try:
        saved = publish.yt_finish_auth(code, _yt_redirect(request))
    except Exception as e:
        return HTMLResponse(f"<p>YouTube not connected: {e}</p>", status_code=400)
    who = saved.get("channel") or "your channel"
    return HTMLResponse(f"<p>Connected to {who}. You can close this tab and go back to the Studio.</p>"
                        "<script>setTimeout(() => window.close(), 1500)</script>")


@app.post("/api/publish/youtube/disconnect")
def youtube_disconnect():
    publish.yt_disconnect()
    return publish_status()


class PublishReq(BaseModel):
    targets: list[str]
    title: str
    caption: str
    privacy: str = "public"


def _publish(job: Job, req: PublishReq) -> None:
    mp4 = job.dir / "reel.mp4"
    for target in req.targets:
        job.publish[target] = {"state": "posting"}
        try:
            if target == "app":
                v = job.verify or {}
                res = appstore.publish(job.dir, job.storyboard, rid=f"{appstore.slug(job.storyboard.title, 40)}-{job.id[:6]}",
                                       checked=v.get("checked"), found=v.get("found"))
            elif target == "youtube":
                res = publish.post_youtube(mp4, req.title, req.caption, req.privacy)
            else:
                res = publish.post_instagram(mp4, req.caption)
            job.publish[target] = {"state": "done", **res}
            job.say("ready", f"Posted to {target}" + (f": {res['url']}" if res.get("url") else ""))
        except Exception as e:
            job.publish[target] = {"state": "error", "error": str(e)}
            job.say("ready", f"Posting to {target} failed: {e}")


@app.post("/api/jobs/{jid}/publish")
def start_publish(jid: str, req: PublishReq):
    job = _get(jid)
    if job.status != "done" or not (job.dir / "reel.mp4").exists():
        raise HTTPException(409, "Export the MP4 first")
    targets = [t for t in dict.fromkeys(req.targets) if t in ("app", "youtube", "instagram")]
    if not targets:
        raise HTTPException(400, "Pick at least one place to post")
    if any(v.get("state") == "posting" for v in job.publish.values()):
        raise HTTPException(409, "Already posting")
    req.targets = targets
    for t in targets:
        job.publish[t] = {"state": "queued"}
    threading.Thread(target=_publish, args=(job, req), daemon=True).start()
    return job.public()


@app.get("/api/samples/{name}")
def sample(name: str):
    if name not in SAMPLES:
        raise HTTPException(404, "Unknown sample")
    return json.loads(SAMPLES[name].read_text())


if WEB_DIST.exists():
    app.mount("/", StaticFiles(directory=WEB_DIST, html=True), name="web")


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    import uvicorn

    env = REPO_ROOT / ".env"  # optional, gitignored: ANTHROPIC_API_KEY, YOUTUBE_*, IG_*
    if env.exists():
        try:
            from dotenv import load_dotenv

            load_dotenv(env, override=False)
            print(f"[studio] loaded settings from {env}")
        except ImportError:
            print("[studio] .env found but python-dotenv is not installed; export the variables instead")

    if not WEB_DIST.exists():
        print(f"[studio] no built frontend at {WEB_DIST}; run `npm run build:web` in renderer/ (API still works)")
    print(f"[studio] open http://{host}:{port}")
    uvicorn.run(app, host=host, port=port, log_level="warning")
