"""kb - KnowledgeBytes command line.

  kb make <url|pdf|text> [--focus "..."] [--out out/]   full pipeline (needs Claude API access)
  kb render <storyboard.json> [--out out/]              narrate + render an existing storyboard
  kb verify <storyboard.json> [--source <url|file>]     fidelity + cue checks only
  kb serve [--port 8000]                                Studio web app (paste URL, preview, edit, export)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from .schema import Source, Storyboard, Theme


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60] or "reel"


def _job_dir(out: Path, title: str) -> Path:
    d = out / f"{time.strftime('%Y%m%d-%H%M%S')}-{_slug(title)}"
    d.mkdir(parents=True, exist_ok=True)
    return d


def add_music(sb: Storyboard, job: Path) -> None:
    from .music import write_bed
    from .render import reel_seconds

    write_bed(job / "music.wav", reel_seconds(sb) + 1)
    sb.theme = (sb.theme or Theme()).model_copy(update={"music": "music.wav"})


PRESENTER_FILE = Path(__file__).resolve().parents[2] / "presenter.json"  # gitignored; see presenter.example.json


def load_presenter(choice: str | None):
    """--presenter FILE | none; else KB_PRESENTER; else ./presenter.json if it exists; else no presenter."""
    import json
    import os

    from .schema import Presenter

    choice = choice or os.environ.get("KB_PRESENTER")
    if choice == "none":
        return None
    path = Path(choice) if choice else PRESENTER_FILE
    if not path.exists():
        if choice:
            raise FileNotFoundError(f"presenter file not found: {path}")
        return None
    return Presenter.model_validate(json.loads(path.read_text()))


def cmd_presenter_photo(args) -> int:
    """Cut a person out of a photo (head and shoulders, transparent background) for the presenter."""
    from PIL import Image, ImageOps

    try:
        from rembg import new_session, remove
    except ImportError:
        print("error: needs rembg: pip install 'rembg[cpu]'", file=sys.stderr)
        return 1
    im = ImageOps.exif_transpose(Image.open(args.image)).convert("RGB")
    if args.crop:
        x, y, w = (int(v) for v in args.crop.split(","))
        im = im.crop((x, y, x + w, y + w))
    cut = remove(im, session=new_session("u2net_human_seg"))
    cut = cut.crop(cut.getbbox() or (0, 0, *cut.size))
    side = max(cut.size)
    sq = Image.new("RGBA", (side, side))
    sq.paste(cut, ((side - cut.width) // 2, side - cut.height))  # stand on the bottom edge
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    sq.resize((600, 600), Image.LANCZOS).save(out)
    print(f"[presenter] cut-out saved to {out}; set \"photo\": \"{out}\" in presenter.json")
    return 0


def stage_presenter(sb: Storyboard, job: Path) -> None:
    """Copy the presenter's photo into the job dir so the renderer (and Studio) can load it."""
    import shutil

    if not (sb.presenter and sb.presenter.photo):
        return
    src = Path(sb.presenter.photo).expanduser()
    if not src.is_absolute():
        src = PRESENTER_FILE.parent / src
    if src.exists():
        shutil.copy(src, job / f"presenter{src.suffix}")
        sb.presenter.photo = f"presenter{src.suffix}"
    elif not (job / sb.presenter.photo).exists():
        print(f"[presenter] photo not found ({src}); using the cartoon")
        sb.presenter.photo = None


def _finish(sb: Storyboard, job: Path, args, source_text: str | None) -> int:
    from .narrate import narrate
    from .render import render
    from .verify import verify

    report = verify(sb, source_text)
    if source_text is not None:
        print(f"[verify] {report.quotes_found}/{report.quotes_checked} source quotes found verbatim")
    for issue in report.issues:
        print(f"[verify] WARN {issue}")
    from .legal import check as legal_check

    lr = legal_check(sb, source_text)
    for issue in lr.issues:
        print(f"[legal] WARN {issue}")
    if source_text is not None and report.quotes_checked and report.quotes_found < report.quotes_checked and args.strict:
        print("[verify] --strict: refusing to render a storyboard with unverified quotes")
        return 2

    if args.watermark:
        sb.theme = (sb.theme or Theme()).model_copy(update={"watermark": True})
    if sb.presenter is None or getattr(args, "presenter", None):
        sb.presenter = load_presenter(getattr(args, "presenter", None))
    stage_presenter(sb, job)

    t = time.time()
    narrate(sb, job, voice=args.voice)
    total = sum(s.audio.durationSec for s in sb.scenes if s.audio)
    print(f"[narrate] {len(sb.scenes)} scenes, {total:.1f}s of audio, voice {sb.voice} ({time.time() - t:.1f}s)")
    if not args.no_music:
        add_music(sb, job)
    (job / "storyboard.json").write_text(sb.model_dump_json(indent=2, by_alias=True, exclude_none=True))

    if args.no_render:
        print(f"[done] storyboard + audio in {job}")
        return 0
    t = time.time()
    out = render(sb, job, job / "reel.mp4", scale=args.scale)
    print(f"[render] {out} ({time.time() - t:.0f}s)")
    return 0


def cmd_make(args) -> int:
    from .director import direct
    from .ingest import ingest
    from .schema import to_storyboard

    doc = ingest(args.source)
    if args.label:
        doc.label = args.label
    if args.source_url:
        doc.url = args.source_url
    print(f"[ingest] {doc.label}: {len(doc.text):,} chars")
    t = time.time()
    stats: dict = {}
    draft = direct(doc, focus=args.focus, stats=stats)
    print(f"[direct] '{draft.title}' - {len(draft.scenes)} scenes, concept: {draft.concept} ({time.time() - t:.0f}s)")
    print(
        f"[direct] {stats['calls']} call(s), {stats['input_tokens']:,} in / {stats['output_tokens']:,} out tokens, "
        f"~${stats['usd']:.3f}"
    )
    theme = Theme(accent=args.accent) if args.accent else None
    sb = to_storyboard(draft, Source(label=doc.label, url=doc.url), theme)
    job = _job_dir(Path(args.out), draft.title)
    (job / "source.md").write_text(doc.text)
    return _finish(sb, job, args, doc.text)


def cmd_series(args) -> int:
    """One source -> a planned 2-4 part series, each part directed, narrated and rendered."""
    from .director import direct, plan_series
    from .ingest import ingest
    from .schema import SeriesInfo, to_storyboard

    doc = ingest(args.source)
    if args.label:
        doc.label = args.label
    if args.source_url:
        doc.url = args.source_url
    print(f"[ingest] {doc.label}: {len(doc.text):,} chars")
    stats: dict = {}
    plan = plan_series(doc, parts=args.parts, stats=stats)
    print(f"[plan] '{plan.series_title}': " + " | ".join(f"{p.part}. {p.title}" for p in plan.parts))
    root = _job_dir(Path(args.out), plan.series_title)
    (root / "source.md").write_text(doc.text)
    (root / "plan.json").write_text(plan.model_dump_json(indent=2))
    sid = root.name.split("-", 2)[-1]
    theme = Theme(accent=args.accent) if args.accent else None
    for part in plan.parts:
        before = stats["usd"]
        draft = direct(doc, stats=stats, series=plan, part=part)
        print(f"[direct] part {part.part}: '{draft.title}' - {len(draft.scenes)} scenes, ~${stats['usd'] - before:.3f}")
        sb = to_storyboard(draft, Source(label=doc.label, url=doc.url), theme)
        sb.series = SeriesInfo(id=sid, title=plan.series_title, part=part.part, total=len(plan.parts))
        job = root / f"part{part.part}"
        job.mkdir(parents=True, exist_ok=True)
        rc = _finish(sb, job, args, doc.text)
        if rc:
            return rc
    print(
        f"[series] {len(plan.parts)} parts in {root} - {stats['calls']} calls, {stats['input_tokens']:,} in / "
        f"{stats['cache_read_tokens']:,} cache-read / {stats['output_tokens']:,} out tokens, ~${stats['usd']:.3f}"
    )
    return 0


def cmd_render(args) -> int:
    sb = Storyboard.model_validate(json.loads(Path(args.storyboard).read_text()))
    source_text = None
    if args.source:
        from .ingest import ingest

        source_text = ingest(args.source).text
    job = _job_dir(Path(args.out), sb.title)
    return _finish(sb, job, args, source_text)


def cmd_verify(args) -> int:
    from .ingest import ingest
    from .verify import verify

    sb = Storyboard.model_validate(json.loads(Path(args.storyboard).read_text()))
    text = ingest(args.source).text if args.source else None
    r = verify(sb, text)
    for i in r.issues:
        print(f"WARN {i}")
    print(f"{r.quotes_found}/{r.quotes_checked} quotes verified; {len(r.issues)} issue(s)")
    return 0 if r.ok else 1


def cmd_publish_app(args) -> int:
    from .appstore import publish
    from .verify import verify

    _load_env()
    job = Path(args.job)
    sb = Storyboard.model_validate_json((job / "storyboard.json").read_text())
    checked = found = None
    text = None
    if args.source:  # URL or file: re-read it so the app can show "N of N quotes verified"
        from .ingest import ingest

        text = ingest(args.source).text
    elif (job / "source.md").exists():
        text = (job / "source.md").read_text()
    if text is not None:
        rep = verify(sb, text)
        checked, found = rep.quotes_checked, rep.quotes_found
        print(f"[verify] {found}/{checked} quotes found in the source")
    res = publish(job, sb, rid=args.id, topic=args.topic, checked=checked, found=found,
                  make_poster=not args.no_poster, published=not args.draft, log=lambda m: print(f"[publish] {m}"))
    if args.draft:
        print(f"[publish] draft '{res['id']}' uploaded, hidden from the app (set published=true in the reels table to show it)")
    else:
        print(f"[publish] live in the app as '{res['id']}' ({res['url']})")
    return 0


def _load_env() -> None:
    """Load the repo's gitignored .env (Supabase / Claude keys) if python-dotenv is available."""
    env = Path(__file__).resolve().parents[2] / ".env"
    if env.exists():
        try:
            from dotenv import load_dotenv

            load_dotenv(env, override=False)
        except ImportError:
            pass


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kb", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--out", default="out", help="output folder (default: out/)")
        sp.add_argument("--voice", default=None, help="voice, e.g. chatterbox:expressive, kokoro:af_heart, kokoro:am_michael, kokoro:bm_george (default: picked from the pool per reel/series)")
        sp.add_argument("--no-music", action="store_true", help="no background bed")
        sp.add_argument("--presenter", default=None, help="cartoon teacher: a presenter JSON file, or 'none' (default: presenter.json if present)")
        sp.add_argument("--watermark", action="store_true", help="add the free-tier watermark")
        sp.add_argument("--no-render", action="store_true", help="stop after narration")
        sp.add_argument("--scale", type=float, default=1.0, help="render scale (0.5 = 540x960 preview)")
        sp.add_argument("--strict", action="store_true", help="refuse to render if any source quote is unverified")

    m = sub.add_parser("make", help="source -> reel (calls Claude)")
    m.add_argument("source", help="URL, PDF path, text file path, or raw text")
    m.add_argument("--focus", help="concept to focus on, e.g. 'consistent hashing'")
    m.add_argument("--accent", help="brand accent colour, e.g. '#22C55E'")
    m.add_argument("--label", help="source label shown in the reel (default: domain or file name)")
    m.add_argument("--source-url", help="original URL, when the source is a saved copy")
    common(m)
    m.set_defaults(fn=cmd_make)

    se = sub.add_parser("series", help="source -> a multi-part series of reels (calls Claude)")
    se.add_argument("source", help="URL, PDF path, text file path, or raw text")
    se.add_argument("--parts", type=int, default=3, help="number of parts (2-4, default 3)")
    se.add_argument("--accent", help="brand accent colour")
    se.add_argument("--label", help="source label shown in the reel")
    se.add_argument("--source-url", help="original URL, when the source is a saved copy")
    common(se)
    se.set_defaults(fn=cmd_series)

    r = sub.add_parser("render", help="storyboard.json -> reel (no Claude call)")
    r.add_argument("storyboard")
    r.add_argument("--source", help="URL or file to verify quotes against")
    common(r)
    r.set_defaults(fn=cmd_render)

    v = sub.add_parser("verify", help="check a storyboard")
    v.add_argument("storyboard")
    v.add_argument("--source")
    v.set_defaults(fn=cmd_verify)

    pa = sub.add_parser("publish-app", help="publish a rendered job to the KnowledgeBytes app (Supabase)")
    pa.add_argument("job", help="job folder containing storyboard.json and reel.mp4")
    pa.add_argument("--id", help="reel id (default: slug of the title)")
    pa.add_argument("--topic", help="feed topic label (default: the hook's kicker)")
    pa.add_argument("--source", help="URL or file to re-check quotes against (default: job/source.md if present)")
    pa.add_argument("--no-poster", action="store_true")
    pa.add_argument("--draft", action="store_true", help="upload but keep hidden from the app (e.g. company-blog reels awaiting permission)")
    pa.set_defaults(fn=cmd_publish_app)

    pp = sub.add_parser("presenter-photo", help="make a presenter cut-out from a photo of you (needs rembg)")
    pp.add_argument("image")
    pp.add_argument("--crop", help="square crop before cutting: x,y,size (head and shoulders work best)")
    pp.add_argument("--out", default=".cache/presenter/me.png")
    pp.set_defaults(fn=cmd_presenter_photo)

    sv = sub.add_parser("serve", help="run the Studio web app")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    sv.set_defaults(fn=lambda a: (__import__("kb.server", fromlist=["serve"]).serve(a.host, a.port), 0)[1])

    args = p.parse_args(argv)
    try:
        return args.fn(args)
    except Exception as e:  # surface pipeline errors cleanly
        from anthropic import APIConnectionError, APIStatusError, AuthenticationError

        if isinstance(e, AuthenticationError):
            print("error: no Claude API credentials. Run `ant auth login` or set ANTHROPIC_API_KEY.", file=sys.stderr)
        elif isinstance(e, (APIStatusError, APIConnectionError)):
            print(f"error: Claude API call failed: {e}", file=sys.stderr)
        else:
            print(f"error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
