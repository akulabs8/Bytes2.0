"""Copyright guardrails for reels made from someone else's writing.

We teach the ideas in our own words and our own visuals; the source is credited
and quoted only briefly. These checks keep the output on that side of the line:

* quotes are short (they ground claims; they are not the content),
* the total quoted text stays a small share of the source,
* narration paraphrases: no long runs of words lifted verbatim from the source,
* the reel credits its source.

Problems come back as plain sentences so the director can repair them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .schema import Storyboard

MAX_QUOTE_WORDS = 25
MAX_QUOTED_SHARE = 0.10  # of the source's words, across one reel
SHARE_MIN_SOURCE_WORDS = 500  # short sources (abstracts, snippets) are judged by quote length alone
MAX_COPIED_RUN = 8  # consecutive narration words found verbatim in the source


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:['’][a-z]+)?", text.lower())


@dataclass
class LegalReport:
    issues: list[str] = field(default_factory=list)
    quoted_words: int = 0
    source_words: int = 0

    @property
    def ok(self) -> bool:
        return not self.issues


def copied_runs(narration: str, source_words: list[str], n: int = MAX_COPIED_RUN) -> list[str]:
    """Runs of n+ narration words that appear verbatim, in order, in the source."""
    grams = {tuple(source_words[i : i + n]) for i in range(len(source_words) - n + 1)}
    w = _words(narration)
    runs, i = [], 0
    while i <= len(w) - n:
        if tuple(w[i : i + n]) in grams:
            j = i + n
            while j < len(w) and tuple(w[j - n + 1 : j + 1]) in grams:
                j += 1
            runs.append(" ".join(w[i:j]))
            i = j
        else:
            i += 1
    return runs


def check(sb: Storyboard, source_text: str | None) -> LegalReport:
    r = LegalReport()
    if not sb.source.label.strip():
        r.issues.append("The reel must credit its source (source.label is empty).")
    src = _words(source_text) if source_text else []
    r.source_words = len(src)
    for i, s in enumerate(sb.scenes, 1):
        where = f"Scene {i} ({s.template})"
        for q in s.source_quotes:
            n = len(_words(q))
            r.quoted_words += n
            if n > MAX_QUOTE_WORDS:
                r.issues.append(f"{where}: quote has {n} words; keep quotes under {MAX_QUOTE_WORDS} words.")
        if src:
            for run in copied_runs(s.narration, src):
                r.issues.append(f"{where}: narration copies the source verbatim (\"{run}\"); say it in your own words.")
    if len(src) >= SHARE_MIN_SOURCE_WORDS and r.quoted_words > MAX_QUOTED_SHARE * len(src):
        r.issues.append(
            f"Quotes total {r.quoted_words} words, over {int(MAX_QUOTED_SHARE * 100)}% of the source; quote less."
        )
    return r
