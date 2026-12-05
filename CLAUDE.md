# KnowledgeBytes

Turns technical writing (URL, PDF or text) into a source-grounded, animated 9:16 explainer reel. Claude writes a JSON storyboard, and fixed Remotion templates render it. Product context and milestones are in `docs/plan.md`.

## Layout
- `pipeline/kb/`: Python package and `kb` CLI. Stages: `ingest.py` → `director.py` (the only Claude API calls: `plan_series` + `direct`) → `verify.py` + `legal.py` (copyright guardrails) → `narrate.py` + `pronounce.py` (Kokoro TTS, Piper fallback) + `music.py` (synthesised bed) → `render.py` (shells out to Remotion).
- `renderer/`: Remotion (React/TS). `src/Reel.tsx` composes scenes; `src/templates/` holds 12 templates: `title_hook`, `series_card`, `architecture`, `pipeline`, `sequence`, `layer_stack`, `stat`, `timeline`, `code_spotlight`, `flow_diagram`, `split_comparison`, `takeaway_card`. Icons are Lucide, mapped in `templates/icons.tsx`.
- `.claude/skills/`: `make-series` (article → Part 1/2/3 by hand) and `new-template` (add a diagram type).
- `pipeline/kb/server.py` + `renderer/web/`: Studio web app (FastAPI + Vite/React with `@remotion/player`, reusing the same templates). In-memory jobs; edits re-voice only scenes whose narration changed. `pipeline/kb/publish.py` posts the exported MP4 to YouTube Shorts / Instagram Reels; `appstore.py` publishes to the KnowledgeBytes mobile app (Supabase `reels` table + bucket) (stdlib HTTP; credentials from `.env`, never committed).
- `examples/consistent-hashing/`: hand-written storyboard and its rendered reel. Use it as the regression sample. `examples/netflix-titus/part{1,2,3}.json` is the golden series (v2 templates). Source texts for company blogs go in `out/sources/` and are never committed.
- `out/`: per-run job folders (gitignored).

## Commands
```bash
python3 -m venv .venv && . .venv/bin/activate && pip install -e pipeline pytest
(cd renderer && npm install)

python -m pytest -q pipeline/tests                       # Python tests (no API key needed)
(cd renderer && npx tsc --noEmit)                        # renderer typecheck
kb render examples/consistent-hashing/storyboard.json    # full narrate+render, no Claude call (~3 min)
kb render <storyboard.json> --scale 0.5 --no-render      # quick narration-only check
kb make <url> --focus "<concept>"                        # full pipeline; needs `ant auth login` or ANTHROPIC_API_KEY
kb series <url> --parts 3                                # plan + direct + render a Part 1/2/3 series
(cd renderer && npm run studio)                          # live template preview
pip install -e "pipeline[server]" && (cd renderer && npm run build:web) && kb serve   # Studio web app on :8000
```
Faster visual check: `npx remotion still src/index.ts Reel out.png --frame=N --scale=0.5` from `renderer/`.

## Rules
- **The storyboard contract lives in two places:** `pipeline/kb/schema.py` (Pydantic) and `renderer/src/types.ts`. Change both together, update `examples/consistent-hashing/storyboard.json` if needed, and run both test commands.
- Layout limits (headline words, code lines and width, node count, label length, …) live in `LIMITS` in `schema.py`. If a template changes how much fits on screen, update `LIMITS` and the matching wording in the `director.py` system prompt.
- Every factual scene must carry verbatim `source_quotes`; `verify.py` checks them. Don't loosen grounding to make output prettier.
- Copyright: narration paraphrases (no 8+ word runs from the source), quotes stay under 25 words and ~10% of the source, the source is credited, no logos. `legal.py` checks this and the director repairs against it. Keep company-blog reels private until permission is settled.
- Cue words (code highlights, diagram packets) must be words in that scene's narration, or animations fall back to even spacing.
- Visual content stays inside the safe zones in `renderer/src/theme.ts` (bottom ~380px and right ~140px are covered by platform UI).
- Voice: each reel picks from `VOICE_POOL` in `narrate.py` (Chatterbox expressive + Kokoro af_heart/am_michael/bm_george), stable per series id or title, so a series keeps one voice. Kokoro model files live in `.cache/kokoro`; Chatterbox runs in its own venv at `.cache/cbx` via `chatterbox_worker.py`; Piper is the fallback. `--voice`, storyboard/scene `voice`, `KB_VOICE`, `KB_TTS=piper` override. Narration is written to be heard (contractions, short sentences, punctuation drives pauses). A cloned voice is `chatterbox:<name>` from `.cache/voices/<name>.wav` (personal; never commit). Music bed is generated per reel (`--no-music` / `KB_MUSIC=0` to skip) and ducked in `Reel.tsx`.
- Presenter: optional cartoon teacher (`Storyboard.presenter`, drawn in `renderer/src/Presenter.tsx`, mouth driven by the scene audio). Config in gitignored `presenter.json` (see `presenter.example.json`) or `--presenter`. `presenter.photo` (a cut-out PNG from `kb presenter-photo`) replaces the cartoon; `presenter.voice` (e.g. a cloned voice) joins the voice rotation, and the presenter only appears in reels spoken in that voice. Never commit the owner's photo or voice sample. It occupies the bottom-left above the platform band; captions shift right when it's on.
- Pronunciation fixes go in `PRONUNCIATIONS` in `pronounce.py`. They affect audio only; captions keep the original spelling.
- Claude API usage: model `claude-opus-5-5`, adaptive thinking, structured outputs via `client.beta.messages.parse`, server-side refusal fallback. The system prompt and source block carry `cache_control`; keep them byte-identical across a series' calls so later parts read from cache. Changing model or effort changes cost per reel (target ₹5), so measure accuracy on the sample set before switching.
- Don't commit `.venv/`, `node_modules/`, `.cache/` (Piper/Kokoro voices) or `out/`.
