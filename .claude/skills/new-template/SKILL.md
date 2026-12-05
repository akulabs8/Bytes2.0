---
name: new-template
description: Add a new animated scene template (diagram type) to the KnowledgeBytes renderer and storyboard contract. Use when a source needs a visual none of the existing templates can show.
---

# Add a scene template

First check the existing 12 (`renderer/src/templates/`): most "new" diagrams fit architecture, pipeline, sequence, layer_stack, stat, timeline or split_comparison with different data. Add a template only when the idea really needs a new layout, and keep it generic (e.g. "matrix", not "netflix-encoding-ladder").

Every template change touches these files. Change them together:

1. **Contract, Python**: `pipeline/kb/schema.py`
   - add the name to `TemplateName`, a `<Name>Data` model with `Field(description=...)` limits, the optional field on `DraftScene`, and the entry in `PAYLOAD_MODELS`;
   - add its limits to `LIMITS` and checks to `_check_v2`.
2. **Contract, TS**: `renderer/src/types.ts`, the data type plus the `Scene` union member.
3. **Renderer**: `renderer/src/templates/<Name>.tsx`
   - draw inside `ContentArea` (safe zones in `theme.ts`: nothing in the bottom ~380 px or right ~140 px);
   - time reveals with `cueTimeSec(scene, cue, i, n)` so they land on spoken words; it falls back to even spacing;
   - use `usePop`, `ramp` and `activeIndex` from `common.tsx`, icons via `Icon` (Lucide; add new names to `IconName` in both contract files and `icons.tsx`);
   - register it in `SceneBody` in `renderer/src/Reel.tsx`. The Studio editor (`renderer/web/src/SceneEditor.tsx`) needs a label; it gets a JSON editor automatically.
4. **Cues**: if the payload has cue words, add its list key to the cue scan in `pipeline/kb/verify.py`.
5. **Director**: describe the payload and when to use it in `TEMPLATES` in `pipeline/kb/director.py`, using the `LIMITS` values.
6. **Golden example**: use it in an `examples/` storyboard and add a test in `pipeline/tests/test_v2.py`.

Verify:
```bash
. .venv/bin/activate && python -m pytest -q pipeline/tests
(cd renderer && npx tsc --noEmit)
```
Then render a still at the scene's middle and end frames, at the longest allowed labels and the maximum item count, and look at it.
