"""Stage 7 - Verify: cheap, local checks before anything is published.

* Source fidelity: every quoted snippet must actually appear in the source.
* Cue sanity: highlight/packet cues must be words in the scene's narration.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .schema import Storyboard


def _norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[`*_#>\[\]()]", " ", s)  # markdown noise from extraction
    return re.sub(r"\s+", " ", s).strip()


def _tokens(s: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", s.lower())


def quote_in_source(quote: str, source: str) -> bool:
    if _norm(quote) in _norm(source):
        return True
    # Tolerate small extraction differences: 85% of the quote's tokens, in order, within a window.
    q, s = _tokens(quote), _tokens(source)
    if not q:
        return False
    need = max(1, int(len(q) * 0.85))
    first = q[0]
    for i, tok in enumerate(s):
        if tok != first:
            continue
        window = s[i : i + len(q) + 6]
        j = hits = 0
        for t in window:
            if j < len(q) and t == q[j]:
                hits += 1
                j += 1
        if hits >= need:
            return True
    return False


@dataclass
class Report:
    issues: list[str] = field(default_factory=list)
    quotes_checked: int = 0
    quotes_found: int = 0

    @property
    def ok(self) -> bool:
        return not self.issues


def verify(sb: Storyboard, source_text: str | None) -> Report:
    r = Report()
    for i, scene in enumerate(sb.scenes, 1):
        where = f"scene {i} ({scene.template})"
        if source_text is not None:
            for q in scene.source_quotes:
                r.quotes_checked += 1
                if quote_in_source(q, source_text):
                    r.quotes_found += 1
                else:
                    r.issues.append(f"{where}: quote not found in source: \"{q[:80]}\"")
        narration_words = set(_tokens(scene.narration))
        d = scene.data
        cues = [x.get("cue") for key in ("highlights", "packets", "steps", "stages", "messages", "layers", "events") for x in d.get(key, [])]
        for cue in cues:
            if cue and not set(_tokens(cue)) <= narration_words:
                r.issues.append(f"{where}: cue '{cue}' is not in the narration; it will fall back to even timing")
    return r
