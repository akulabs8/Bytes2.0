# KnowledgeBytes

Paste a technical blog URL, a PDF, or raw text. Get a source-grounded, animated 9:16 explainer reel ready for LinkedIn, X and YouTube Shorts.

Instead of generating video pixels, the AI **understands** the content and **directs** scenes. Claude writes a constrained JSON storyboard, and five fixed motion-graphics templates render it. That keeps output cheap, deterministic, and readable for code and diagrams.

**Sample:** [`examples/consistent-hashing/reel.mp4`](examples/consistent-hashing/reel.mp4) (41 s, 1080×1920, local TTS voiceover, word-synced captions).

## Pipeline

| Stage | Where | What it does |
|---|---|---|
| 1. Ingest | `pipeline/kb/ingest.py` | URL (trafilatura), PDF (PyMuPDF) or text to clean text |
| 2–3, 5. Understand, script, direct | `pipeline/kb/director.py` | One structured-output call to Claude. It picks one concept, writes the narration, maps it to templates and quotes the source for every claim. Layout-limit violations go back to Claude for a repair turn. |
| 4. Narrate | `pipeline/kb/narrate.py`, `pronounce.py` | Audio first: Piper TTS per scene, with technical terms rewritten for speech (`kubectl` → "cube control"). Scene length comes from the real audio. |
| 6. Render | `renderer/` (Remotion), `pipeline/kb/render.py` | 5 templates, animated captions and progress bar, to H.264 MP4 |
| 7. Verify | `pipeline/kb/verify.py` | Every quoted snippet must appear in the source; animation cues must be words in the narration |

### The 5 templates
`title_hook` · `code_spotlight` (line-range highlights synced to narration) · `flow_diagram` (`vertical` or `ring` layout, with animated packets) · `split_comparison` · `takeaway_card`. Hard limits (8-word headlines, 12 code lines, 5 nodes, …) live in `pipeline/kb/schema.py` so nothing overflows on a phone.

## Setup

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -e pipeline pytest
(cd renderer && npm install)
```

**Voice.** For the natural Kokoro voice (recommended), download its two model files (~350 MB) once:
```bash
mkdir -p .cache/kokoro && cd .cache/kokoro
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
```
Without them, narration falls back to Piper, which downloads its voice (~120 MB) into `.cache/piper/` on first run.

**Voice mix.** So the feed doesn't sound the same reel after reel, each reel takes a voice from `VOICE_POOL` in `narrate.py`: Chatterbox "expressive", Kokoro Heart, Michael and George. The pick is stable, from the series id (all parts of a series share one voice) or the title. Override it with `--voice` (`kokoro:af_heart`, `chatterbox:expressive`, `piper:en_US-ryan-high`), the storyboard's `voice`, a scene's `voice`, or `KB_VOICE`. Engines that aren't installed drop out of the pool. Chatterbox is the most expressive, and it needs PyTorch, so it runs in its own venv (~1.5 GB, about 3–4× real time on a CPU, much faster on a GPU or Apple Silicon):
```bash
python3 -m venv .cache/cbx
.cache/cbx/bin/pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu   # drop the index URL on a Mac
.cache/cbx/bin/pip install chatterbox-tts
```
Point `KB_CHATTERBOX_PYTHON` at another interpreter if it lives elsewhere.

**Your cartoon presenter and your voice.** A cartoon teacher can sit in the bottom-left corner of every reel: drawn in code (`renderer/src/Presenter.tsx`), it talks in time with the narration, blinks, sways and waves hello. Copy `presenter.example.json` to `presenter.json` (gitignored) and tweak skin, hair, beard, glasses, headphones and outfit; `kb render`/`make`/`series` pick it up, or pass `--presenter FILE` / `--presenter none`. To narrate in your own voice, record 10–20 s of clean speech (quiet room, normal pace) and save it as `.cache/voices/me.wav` (mono WAV: `ffmpeg -i rec.m4a -ac 1 -ar 24000 .cache/voices/me.wav`), then use `--voice chatterbox:me`, or set `"voice": "chatterbox:me"` in a storyboard. Chatterbox clones it zero-shot; the sample never leaves your machine and is never committed.

**A real photo instead of the cartoon.** `kb presenter-photo me.jpg --crop x,y,size` cuts you out of a photo (needs `pip install 'rembg[cpu]'`) into `.cache/presenter/me.png`. Set `"photo": ".cache/presenter/me.png"` in `presenter.json` and the reel shows your photo: it pops in with a wave, bobs and leans as the voice speaks, and its ring glows in time with it (the mouth does not move; true lip-sync needs a GPU model). Set `"voice": "chatterbox:me"` there too and your voice joins the rotation: reels picked for your voice show you as the presenter, the rest use the other voices without you. Photos and voice samples stay in gitignored `.cache/`. Each reel also gets a quiet music bed we synthesise ourselves (`--no-music` to skip). Rendering needs Node 18+ and a headless Chrome. Remotion downloads one automatically, or set `REMOTION_BROWSER_EXECUTABLE`.

Claude API access (only for `kb make`):
```bash
ant auth login   # or: export ANTHROPIC_API_KEY=...
```

## Usage

```bash
# Full pipeline: source → Claude storyboard → narration → MP4
kb make https://en.wikipedia.org/wiki/Consistent_hashing --focus "consistent hashing"

# Re-render a storyboard (hand-edited or from an earlier run). No Claude call.
kb render examples/consistent-hashing/storyboard.json

# Options: --watermark (free tier), --accent '#22C55E', --scale 0.5 (fast preview), --strict, --no-render
kb verify out/<job>/storyboard.json --source https://...

# Live-preview templates in the browser
(cd renderer && npm run studio)
```

### Studio (web app)

A browser UI for the whole flow: paste a URL or text, watch the pipeline stages and cost, preview the reel live, edit any scene (changed narration is re-voiced), then export and download the MP4.

```bash
pip install -e "pipeline[server]"
(cd renderer && npm run build:web)   # builds renderer/web-dist, served by kb serve
kb serve                             # http://127.0.0.1:8000
```

"Load the sample storyboard" works without an API key. For frontend work, run `kb serve` plus `(cd renderer && npm run dev:web)`, which proxies `/api` to port 8000.

### Publishing to the KnowledgeBytes app

The mobile app (Expo, repo `akulabs8/KnowedgeBytes`, Reels tab) plays reels from Supabase. One-time: run `supabase/reels.sql` from the app repo in the Supabase SQL editor, then put `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `.env`. Then either tick **KnowledgeBytes app** in the Studio's Post panel, or:

```bash
kb publish-app out/<job> --topic "Distributed systems" --source <url>   # upload MP4 + poster, upsert the row
scripts/seed_app.sh                                                     # render + publish the example reels
```

### Posting to YouTube Shorts and Instagram Reels

After an export, the Studio's **Post** panel uploads the MP4 straight to your accounts, with an editable caption drafted from the storyboard (hook, takeaway, source credit). Put credentials in `.env` (copy `.env.example`); `kb serve` loads it.

**YouTube Shorts** (one-time setup, about 10 minutes):
1. In Google Cloud Console, create a project and enable **YouTube Data API v3**.
2. Set up the OAuth consent screen (External, Testing) and add your Google account as a test user.
3. Create an OAuth client ID of type **Web application** with redirect URI `http://127.0.0.1:8000/api/publish/youtube/callback`.
4. Put the client ID and secret in `.env`, restart `kb serve`, and click **Connect** in the Post panel.

The refresh token is stored in `.cache/publish/youtube.json`. Vertical videos under 3 minutes are Shorts automatically, and `#Shorts` is added to the title. Google may keep uploads from an unaudited API project **private** until the project passes a YouTube API compliance audit; the Studio shows the visibility YouTube actually applied.

**Instagram Reels** (needs a Business or Creator account):
1. Create an app at developers.facebook.com and add the **Instagram API with Instagram Login** product.
2. Add your account as an Instagram tester and accept the invite in the Instagram app.
3. Generate an access token with `instagram_business_basic` and `instagram_business_content_publish`, and set `IG_ACCESS_TOKEN`.

The file is uploaded directly (no public URL needed). Instagram then processes it for up to a minute or two before it's published. Tokens expire after about 60 days. Publishing is limited to 50 posts per 24 hours per account.

Each run writes `out/<timestamp>-<slug>/` with `source.md`, `storyboard.json`, `audio/`, `props.json` and `reel.mp4`.

## Series (Part 1/2/3)

```bash
kb series https://example.com/engineering-post --parts 3     # plan, then direct + render each part
```
Claude plans the parts (problem → solution → results), then writes each part. The system prompt and the source are cached, so parts 2 and 3 read the source at the cache price. Every part is checked for layout limits, verbatim quotes, cue words and the copyright guardrails in `pipeline/kb/legal.py`, and repaired if needed. `examples/netflix-titus/` is a hand-written golden series; `.claude/skills/make-series` describes the manual workflow.

## Tests
```bash
python -m pytest -q pipeline/tests      # schema limits, verification, timing, director repair loop
(cd renderer && npx tsc --noEmit)
```

## Licensing notes (check before charging customers)
- **Remotion** is free for individuals and small companies; larger teams need a paid company license. Check remotion.dev/license.
- **Kokoro** (model weights) is Apache-2.0; `kokoro-onnx` is MIT. **Lucide** icons are ISC. The music bed is generated in code (`pipeline/kb/music.py`), so there is nothing to license.
- **Source content**: reels teach ideas in our own words with short credited quotes (`legal.py` enforces this). Adapting a company's blog is still a derivative use: get permission or legal advice before monetising, and honour takedown requests.
- **Chatterbox** (Resemble AI) is MIT; its audio carries an inaudible Perth watermark marking it as AI-generated.
- **piper-tts** is GPL-3.0, and each Piper voice has its own license. Confirm the voice permits commercial use, or swap in a cloud TTS.

## Roadmap
See [`docs/plan.md`](docs/plan.md).

## Feed prototype

`prototype/feed/` is a phone-style feed of finished reels: swipe through them, and a "Where this comes from" panel shows each scene's narration beside the verbatim source quotes, highlighted as the reel plays. Build it from rendered jobs:

```bash
python prototype/feed/build.py spec1.json spec2.json ...   # writes prototype/feed/dist/
(cd prototype/feed/dist && python -m http.server 8765)
```

Each spec is `{"id", "job": "out/<job dir>", "topic", "source_text": "<saved source, to re-check quotes>"}`.
