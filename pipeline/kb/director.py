"""Stages 2, 3 and 5 - Understand, Script, Direct.

One structured-output call to Claude reads the source, picks one teachable
concept, writes the narration and maps it onto the five templates. Layout
limits are checked locally; violations go back to Claude for a repair turn.
"""

from __future__ import annotations

import anthropic

from .ingest import SourceDoc
from .schema import LIMITS, DraftStoryboard, WireStoryboard, check_limits, from_wire

MODEL = "claude-opus-5-5"
MAX_REPAIRS = 2

SYSTEM = f"""You are the director of KnowledgeBytes, which turns technical writing into 45-75 second vertical (9:16) explainer reels for software engineers on LinkedIn, X and YouTube Shorts.

Your job: read the source, choose ONE teachable concept from it, and produce a storyboard of {LIMITS['scenes_min']}-{LIMITS['scenes_max']} scenes.

Story arc: hook (why should an engineer care) -> the problem or naive approach -> how it works -> a concrete example -> the trade-off or result -> one-sentence takeaway.

Each scene has a template, its narration, its source_quotes, and data_json: the template's payload as a JSON object string with exactly these fields (null where optional):
- title_hook: {{"headline": str, "kicker": str|null}}
- code_spotlight: {{"language": str, "filename": str|null, "code": str, "highlights": [{{"startLine": int, "endLine": int, "cue": str|null, "note": str|null}}]}}
- flow_diagram: {{"layout": "vertical"|"ring", "nodes": [{{"id": str, "label": str, "kind": "client"|"server"|"cache"|"database"|"queue"|"key"|"service"}}], "edges": [{{"from": id, "to": id, "label": str|null}}], "packets": [{{"path": [id, ...], "cue": str|null, "label": str|null}}]}}
- split_comparison: {{"top": SIDE, "bottom": SIDE}} where SIDE = {{"title": str, "badge": "bottleneck"|"optimized"|"neutral", "points": [str], "metrics": [{{"label": str, "value": str}}]}}
- takeaway_card: {{"takeaway": str}}
Line numbers are 1-based and inclusive. Highlight notes are at most 7 words.

Templates:
- title_hook: always the first scene. Headline of at most {LIMITS['headline_words']} words that creates curiosity; optional short kicker such as "System Design".
- code_spotlight: a short snippet (at most {LIMITS['code_lines']} lines, at most {LIMITS['code_line_chars']} characters per line). Prefer code from the source; if you simplify it, keep it faithful. Each highlight covers a line range and names a cue word.
- flow_diagram: architecture or request flow with at most {LIMITS['nodes']} nodes, labels at most {LIMITS['node_label_words']} words and {LIMITS['node_label_chars']} characters. Use layout "ring" for hash rings or other cyclic structures (nodes are placed clockwise in array order; packets travel clockwise), otherwise "vertical" (nodes top to bottom in array order). Packets animate data moving along a path of node ids.
- split_comparison: before/after or A vs B, each side titled in at most {LIMITS['side_title_words']} words, with 1-3 points of at most {LIMITS['point_words']} words and 0-3 metrics whose values are at most {LIMITS['metric_value_chars']} characters (e.g. "~1.5M/min"). Use badge "bottleneck" for the worse side and "optimized" for the better one, or "neutral" for a genuine trade-off.
- takeaway_card: always the last scene. One sentence, at most {LIMITS['takeaway_words']} words, that a viewer could repeat to a colleague.

Rules:
- Ground every factual claim in the source. Put 1-3 verbatim snippets (copied character for character, 5-25 words) that support each scene in source_quotes. Do not invent numbers, benchmarks or quotes; a metric must be stated in the source or follow from simple arithmetic on it.
- Narration is spoken aloud: conversational, concrete, at most {LIMITS['narration_words']} words per scene, no markdown, no emoji, no URLs. Spell numbers the way a person says them when it helps listening.
- Every cue must be a single word that appears in that same scene's narration, at the moment the visual should react.
- Visual text must be short; the narration carries the detail.
- Vary the visuals: never use the same template in two consecutive scenes, and use any middle template at most twice.
- Narration may frame and connect ideas, but must not add facts, numbers or claims the source does not make.
- Write for working engineers: precise and fast, no filler like "In today's video"."""


class DirectorError(RuntimeError):
    pass


def _user_prompt(doc: SourceDoc, focus: str | None) -> str:
    focus_line = f"\nFocus on this concept if the source covers it: {focus}\n" if focus else ""
    return (
        f"<source label=\"{doc.label}\" title=\"{doc.title or ''}\">\n{doc.text}\n</source>\n"
        f"{focus_line}\nCreate the storyboard."
    )


# USD per million tokens (input, output) - update when pricing changes.
PRICES = {"claude-opus-5-5": (4.0, 20.0)}


def direct(
    doc: SourceDoc,
    focus: str | None = None,
    client: anthropic.Anthropic | None = None,
    stats: dict | None = None,
) -> DraftStoryboard:
    """Returns a storyboard that passes the layout limits. If `stats` is given, it is
    filled with calls, input/output tokens and an estimated USD cost."""
    client = client or anthropic.Anthropic()
    stats = stats if stats is not None else {}
    stats.update(calls=0, input_tokens=0, output_tokens=0, usd=0.0)
    messages: list = [{"role": "user", "content": _user_prompt(doc, focus)}]

    for attempt in range(MAX_REPAIRS + 1):
        response = client.beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            thinking={"type": "adaptive"},
            output_config={"effort": "high"},
            # On a safety decline, the API retries on a fallback model in the same call.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_format=WireStoryboard,
            messages=messages,
        )
        usage = getattr(response, "usage", None)
        if usage is not None:
            p_in, p_out = PRICES.get(MODEL, (0.0, 0.0))
            stats["calls"] += 1
            stats["input_tokens"] += usage.input_tokens
            stats["output_tokens"] += usage.output_tokens
            stats["usd"] += (usage.input_tokens * p_in + usage.output_tokens * p_out) / 1e6
        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            raise DirectorError(f"Claude declined this source ({getattr(details, 'category', None)}).")
        if response.stop_reason == "max_tokens":
            raise DirectorError("Storyboard generation hit max_tokens; try a shorter source or a --focus.")
        wire = response.parsed_output
        if wire is None:
            raise DirectorError("Claude returned no storyboard.")

        draft, problems = from_wire(wire)
        if not problems:
            problems = check_limits(draft)
        if not problems:
            return draft
        if attempt == MAX_REPAIRS:
            raise DirectorError("Storyboard still breaks layout limits:\n- " + "\n- ".join(problems))
        # Keep the full assistant turn (including thinking blocks) and ask for a fix.
        messages.append({"role": "assistant", "content": response.content})
        messages.append(
            {
                "role": "user",
                "content": "The storyboard breaks these layout limits. Return the full corrected storyboard:\n- "
                + "\n- ".join(problems),
            }
        )
    raise AssertionError("unreachable")
