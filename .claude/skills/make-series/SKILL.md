---
name: make-series
description: Turn one engineering blog post (Netflix, Uber, etc.) into a 2-4 part KnowledgeBytes reel series - problem first, then solution, then results - with verified quotes and the legal checks passing. Use when asked to make a series, multi-part reel, or "Part 1/2/3" from an article.
---

# Make a reel series from one article

The production engine does this in one command (`kb series <url> --parts 3`, needs Claude API credentials). This skill is for doing it by hand in Claude Code: when there are no API credentials, when the source needs judgment, or to make a golden example. Both paths use the same contract, checks and templates.

## 1. Get the source text (never commit it)
- `kb make`/`kb series` ingest URLs themselves. For a hand-written series, save the text to `out/sources/<slug>.md` (gitignored: it is someone else's copyrighted writing).
- Medium-hosted blogs (netflixtechblog.com) block page fetches; their RSS feed has the full text: `https://netflixtechblog.com/feed`. Extract it with trafilatura.

## 2. Plan the parts
Read the whole post, then write a plan of 2-4 parts:
- Part 1, **problem**: what hurt, for whom, and why the obvious fix fails.
- Middle, **options/solution**: what they considered and how the chosen design works.
- Last, **results**: costs, trade-offs, numbers the source states, when to use it.
Each part teaches distinct points and stands alone. 4-7 scenes each, 45-75 s.

## 3. Write each part as a storyboard
Follow `examples/netflix-titus/part{1,2,3}.json`, the golden example.
- `series`: `{id, title, part, total}` on every part. Part 1 opens with `title_hook`; later parts open with `series_card` (with a recap). Every part ends with `takeaway_card`; set `next` on all parts except the last.
- Pick templates by idea (catalogue: the `TEMPLATES` text in `pipeline/kb/director.py`, limits in `LIMITS` in `pipeline/kb/schema.py`): architecture = components and links, pipeline = ordered steps, sequence = who calls whom, layer_stack = lists/layers/options, stat = one number, timeline = events, split_comparison = before/after.
- Narration: at most 45 words, our own words. Never copy 8+ words from the source.
- `source_quotes`: 1-3 verbatim snippets per scene, at most 25 words each.
- Cue words: single words from that scene's narration, in spoken order.
- Credit the company by name; never imply they made or endorse the reel. No logos.

## 4. Check before rendering (all must be clean)
```bash
. .venv/bin/activate
for i in 1 2 3; do kb verify examples/<slug>/part$i.json --source out/sources/<slug>.md; done
python -m pytest -q pipeline/tests
```
`kb render` also prints `[legal]` warnings (quote length, copied narration, quoted share). Fix every warning; don't loosen the checks.

## 5. Render and look
```bash
kb render examples/<slug>/part1.json --source out/sources/<slug>.md      # one pool voice for the whole series + music bed
```
Check a still for each scene: `npx remotion still src/index.ts Reel out.png --props=<job>/props.json --public-dir=<job> --frame=N --scale=0.5` from `renderer/`. Look for overflow, overlaps and empty space.

## 6. Publish
Keep company-blog series **private** (local or unlisted) until the user has decided on permission. `kb publish-app <job> --source <file>` puts a reel in the app.
