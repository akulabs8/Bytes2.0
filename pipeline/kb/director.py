"""Stages 2, 3 and 5 - Understand, Script, Direct.

One structured-output call to Claude reads the source, picks one teachable
concept, writes the narration and maps it onto the five templates. Layout
limits are checked locally; violations go back to Claude for a repair turn.
"""

from __future__ import annotations

import anthropic

from .ingest import SourceDoc
from .schema import LIMITS, DraftStoryboard, check_limits

MODEL = "claude-opus-5-5"
MAX_REPAIRS = 2

SYSTEM = f"""You are the director of KnowledgeBytes, which turns technical writing into 45-75 second vertical (9:16) explainer reels for software engineers on LinkedIn, X and YouTube Shorts.

Your job: read the source, choose ONE teachable concept from it, and produce a storyboard of {LIMITS['scenes_min']}-{LIMITS['scenes_max']} scenes.

Story arc: hook (why should an engineer care) -> the problem or naive approach -> how it works -> a concrete example -> the trade-off or result -> one-sentence takeaway.

Templates (fill exactly the payload field named after the scene's template; leave the others null):
- title_hook: always the first scene. Headline of at most {LIMITS['headline_words']} words that creates curiosity; optional short kicker such as "System Design".
- code_spotlight: a short snippet (at most {LIMITS['code_lines']} lines, at most {LIMITS['code_line_chars']} characters per line). Prefer code from the source; if you simplify it, keep it faithful. Each highlight covers a line range and names a cue word.
- flow_diagram: architecture or request flow with at most {LIMITS['nodes']} nodes, labels at most {LIMITS['node_label_words']} words and {LIMITS['node_label_chars']} characters. Use layout "ring" for hash rings or other cyclic structures (nodes are placed clockwise in array order; packets travel clockwise), otherwise "vertical" (nodes top to bottom in array order). Packets animate data moving along a path of node ids.
- split_comparison: before/after or A vs B, each side with 1-3 short points and 0-3 metrics. Use badge "bottleneck" for the worse side and "optimized" for the better one, or "neutral" for a genuine trade-off.
- takeaway_card: always the last scene. One sentence, at most {LIMITS['takeaway_words']} words, that a viewer could repeat to a colleague.

Rules:
- Ground every factual claim in the source. Put 1-3 verbatim snippets (copied character for character, 5-25 words) that support each scene in source_quotes. Do not invent numbers, benchmarks or quotes; a metric must be stated in the source or follow from simple arithmetic on it.
- Narration is spoken aloud: conversational, concrete, at most {LIMITS['narration_words']} words per scene, no markdown, no emoji, no URLs. Spell numbers the way a person says them when it helps listening.
- Every cue must be a single word that appears in that same scene's narration, at the moment the visual should react.
- Visual text must be short; the narration carries the detail.
- Write for working engineers: precise and fast, no filler like "In today's video"."""


class DirectorError(RuntimeError):
    pass


def _user_prompt(doc: SourceDoc, focus: str | None) -> str:
    focus_line = f"\nFocus on this concept if the source covers it: {focus}\n" if focus else ""
    return (
        f"<source label=\"{doc.label}\" title=\"{doc.title or ''}\">\n{doc.text}\n</source>\n"
        f"{focus_line}\nCreate the storyboard."
    )


def direct(doc: SourceDoc, focus: str | None = None, client: anthropic.Anthropic | None = None) -> DraftStoryboard:
    client = client or anthropic.Anthropic()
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
            output_format=DraftStoryboard,
            messages=messages,
        )
        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            raise DirectorError(f"Claude declined this source ({getattr(details, 'category', None)}).")
        if response.stop_reason == "max_tokens":
            raise DirectorError("Storyboard generation hit max_tokens; try a shorter source or a --focus.")
        draft = response.parsed_output
        if draft is None:
            raise DirectorError("Claude returned no storyboard.")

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
