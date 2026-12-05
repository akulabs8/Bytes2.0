"""Stages 2, 3 and 5 - Understand, Script, Direct.

Structured-output calls to Claude:

* ``plan_series`` splits one source into a 2-4 part series (problem first, then
  the solution, then results).
* ``direct`` writes one reel: narration, quotes and template payloads. Layout
  limits, quote verification and the legal checks run locally; problems go
  back to Claude for a repair turn.

Prompt caching: the system prompt and the source are the first two blocks of
every request and carry cache breakpoints, so every part of a series (and every
repair turn) reads them from cache at a fraction of the input price.
"""

from __future__ import annotations

import anthropic

from .ingest import SourceDoc
from .schema import (
    LIMITS,
    DraftStoryboard,
    PartPlan,
    SeriesPlan,
    Source,
    WireStoryboard,
    check_limits,
    from_wire,
    to_storyboard,
)

MODEL = "claude-opus-5-5"
EFFORT = "high"
MAX_REPAIRS = 2
L = LIMITS

TEMPLATES = f"""Each scene has a template, its narration, its source_quotes, and data_json: the template's payload as a JSON object string with exactly these fields (null where optional). ICON is one of: user, phone, tv, browser, server, database, cache, queue, cloud, llm, service, shield, chart, search, file, code, lock, globe, container, cpu, network, bell, graph, gateway, storage, clock, alert, check, video, image, book, tool.

- title_hook: {{"headline": str, "kicker": str|null}}. Always the first scene of a standalone reel or part 1. Headline of at most {L['headline_words']} words that creates curiosity.
- series_card: {{"part": int, "total": int, "series_title": str, "heading": str, "recap": [str]}}. The first scene of part 2 onwards instead of a title_hook: heading at most {L['headline_words']} words, 0-{L['recap_items']} "previously" points of at most {L['recap_words']} words. Needs no source quotes.
- architecture: {{"components": [{{"id": str, "label": str, "icon": ICON, "group": str|null}}], "links": [{{"from": id, "to": id, "label": str|null, "dashed": bool}}], "steps": [{{"focus": [id, ...], "cue": str|null, "caption": str|null}}]}}. A system diagram: 2-{L['components']} components (one column up to 3, otherwise rows of two in array order; components sharing a group get a labelled box, so list them together), labels at most {L['component_label_chars']} characters, link labels at most {L['link_label_chars']}. Up to {L['steps']} steps light up components as the narration reaches each cue; step captions at most {L['step_caption_chars']} characters.
- pipeline: {{"stages": [{{"label": str, "detail": str|null, "icon": ICON, "cue": str|null}}]}}. {L['stages_min']}-{L['stages']} stages top to bottom, labels at most {L['stage_label_chars']} characters, details at most {L['detail_words']} words. For processes, request paths and multi-step workflows.
- sequence: {{"actors": [{{"id": str, "label": str, "icon": ICON}}], "messages": [{{"from": id, "to": id, "label": str, "cue": str|null, "dashed": bool}}]}}. A sequence diagram: {L['actors_min']}-{L['actors']} actors (labels at most {L['actor_label_chars']} characters), 1-{L['messages']} messages (labels at most {L['message_label_chars']} characters; dashed for replies or async).
- layer_stack: {{"layers": [{{"label": str, "note": str|null, "cue": str|null}}]}}. {L['layers_min']}-{L['layers']} items revealed one by one: layers of a stack, a list of options, a family of problems. Labels at most {L['layer_label_chars']} characters, notes at most {L['detail_words']} words.
- stat: {{"value": str, "label": str, "bars": [{{"label": str, "value": number, "display": str}}]}}. One hero number (at most {L['stat_value_chars']} characters) with what it measures (at most {L['stat_label_words']} words), plus 0-{L['bars']} bars comparing numbers. Only numbers the source states.
- timeline: {{"events": [{{"time": str, "label": str, "cue": str|null}}]}}. {L['events_min']}-{L['events']} events in order; time at most {L['event_time_chars']} characters (a date, a duration, or a word like "Then"), labels at most {L['detail_words']} words.
- code_spotlight: {{"language": str, "filename": str|null, "code": str, "highlights": [{{"startLine": int, "endLine": int, "cue": str|null, "note": str|null}}]}}. At most {L['code_lines']} lines of at most {L['code_line_chars']} characters, only code from the source (simplify faithfully). Lines are 1-based and inclusive; notes at most 7 words.
- flow_diagram: {{"layout": "vertical"|"ring", "nodes": [{{"id": str, "label": str, "kind": "client"|"server"|"cache"|"database"|"queue"|"key"|"service"}}], "edges": [{{"from": id, "to": id, "label": str|null}}], "packets": [{{"path": [id, ...], "cue": str|null, "label": str|null}}]}}. Animated data moving along nodes; at most {L['nodes']} nodes with labels of at most {L['node_label_words']} words and {L['node_label_chars']} characters. Use "ring" for hash rings or other cyclic structures. Prefer architecture for static system diagrams.
- split_comparison: {{"top": SIDE, "bottom": SIDE}} where SIDE = {{"title": str, "badge": "bottleneck"|"optimized"|"neutral", "points": [str], "metrics": [{{"label": str, "value": str}}]}}. Before/after or A vs B; titles at most {L['side_title_words']} words and {L['side_title_chars']} characters, 1-3 points of at most {L['point_words']} words, 0-3 metrics of at most {L['metric_value_chars']} characters.
- takeaway_card: {{"takeaway": str, "next": str|null}}. Always the last scene: one sentence of at most {L['takeaway_words']} words a viewer could repeat to a colleague. In a series, "next" teases the next part in at most {L['next_words']} words (null on the last part)."""

SYSTEM = f"""You are the director of KnowledgeBytes, which turns technical writing into 45-75 second vertical (9:16) explainer reels for software engineers.

Your job: read the source and produce a storyboard of {L['scenes_min']}-{L['scenes_max']} scenes that teaches ONE concept (or, in a series, the one part you are asked for).

Story arc: hook (why should an engineer care) -> the problem or naive approach -> how it works -> a concrete example -> the trade-off or result -> one-sentence takeaway. In a series, part 1 explains the problem, later parts the solution and the results.

{TEMPLATES}

Pick the template that matches the idea: architecture for components and how they connect, pipeline for steps in order, sequence for who calls whom, layer_stack for lists and layers, stat for one striking number, timeline for events over time, split_comparison for before/after, code_spotlight only when the source shows code.

Rules:
- Ground every factual claim in the source. Put 1-3 verbatim snippets (copied character for character, 5-25 words) that support each scene in source_quotes. Do not invent numbers, benchmarks or quotes; a number must be stated in the source or follow from simple arithmetic on it.
- Teach in your own words. Narration must paraphrase: never copy a run of 8 or more words from the source into narration. Quotes are evidence, not script.
- Narration is performed by a voice, so write it to be heard, the way a sharp engineer explains something to a friend: contractions (it's, don't, that's), short sentences mixed with longer ones, "you" where it fits, and now and then a question or a turn like "Here's the thing:" or "And the surprise?". Punctuation drives the delivery: commas are short breaths, question marks lift, and "..." is a longer dramatic pause (use it at most twice per reel). No stage directions, markdown, emoji or URLs. At most {L['narration_words']} words per scene.
- Every cue must be a single word that appears in that same scene's narration, at the moment the visual should react. Order cues as they are spoken.
- Visual text must be short; the narration carries the detail.
- Vary the visuals: never use the same template in two consecutive scenes, and use any middle template at most twice.
- Narration may frame and connect ideas, but must not add facts, numbers or claims the source does not make.
- Credit the company or author by name when it helps ("Netflix found..."), but never imply they made or endorse this reel.
- Write for working engineers: precise and fast, no filler like "In today's video"."""

PLAN_SYSTEM = """You plan short explainer series for KnowledgeBytes. Each part is a 45-75 second vertical reel for software engineers that teaches one concept from the source.

Split the source into the requested number of parts:
- Part 1 is the problem: what hurt, for whom, and why the obvious fix is not enough.
- Middle parts are the options considered and the solution: how it works.
- The last part is the results and trade-offs: costs, numbers the source states, when to use it.
Each part must stand on its own for a viewer who skipped the others, and no two parts may teach the same point. Only plan what the source actually covers; if it cannot fill the parts, use fewer."""


class DirectorError(RuntimeError):
    pass


# USD per million tokens - update when pricing changes.
PRICES = {"claude-opus-5-5": {"input": 4.0, "output": 20.0, "cache_write": 5.0, "cache_read": 0.20}}


def _new_stats(stats: dict | None) -> dict:
    stats = stats if stats is not None else {}
    for k in ("calls", "input_tokens", "output_tokens", "cache_write_tokens", "cache_read_tokens"):
        stats.setdefault(k, 0)
    stats.setdefault("usd", 0.0)
    return stats


def _account(stats: dict, response) -> None:
    u = getattr(response, "usage", None)
    if u is None:
        return
    p = PRICES.get(MODEL, {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0})
    cw = getattr(u, "cache_creation_input_tokens", 0) or 0
    cr = getattr(u, "cache_read_input_tokens", 0) or 0
    stats["calls"] += 1
    stats["input_tokens"] += u.input_tokens
    stats["output_tokens"] += u.output_tokens
    stats["cache_write_tokens"] += cw
    stats["cache_read_tokens"] += cr
    stats["usd"] += (u.input_tokens * p["input"] + u.output_tokens * p["output"] + cw * p["cache_write"] + cr * p["cache_read"]) / 1e6


def _system(text: str) -> list[dict]:
    return [{"type": "text", "text": text, "cache_control": {"type": "ephemeral"}}]


def _source_block(doc: SourceDoc) -> dict:
    """Identical for every call on this source, so it is written to cache once and read after."""
    return {
        "type": "text",
        "text": f"<source label=\"{doc.label}\" title=\"{doc.title or ''}\">\n{doc.text}\n</source>",
        "cache_control": {"type": "ephemeral"},
    }


def _call(client, system: str, messages: list, output_format, stats: dict):
    response = client.beta.messages.parse(
        model=MODEL,
        max_tokens=16000,
        system=_system(system),
        thinking={"type": "adaptive"},
        output_config={"effort": EFFORT},
        # On a safety decline, the API retries on a fallback model in the same call.
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_format=output_format,
        messages=messages,
    )
    _account(stats, response)
    if response.stop_reason == "refusal":
        details = getattr(response, "stop_details", None)
        raise DirectorError(f"Claude declined this source ({getattr(details, 'category', None)}).")
    if response.stop_reason == "max_tokens":
        raise DirectorError("Generation hit max_tokens; try a shorter source or a --focus.")
    if response.parsed_output is None:
        raise DirectorError("Claude returned no structured output.")
    return response


def plan_series(doc: SourceDoc, parts: int = 3, client: anthropic.Anthropic | None = None, stats: dict | None = None) -> SeriesPlan:
    client = client or anthropic.Anthropic()
    stats = _new_stats(stats)
    messages = [{"role": "user", "content": [_source_block(doc), {"type": "text", "text": f"Plan a {parts}-part series."}]}]
    plan = _call(client, PLAN_SYSTEM, messages, SeriesPlan, stats).parsed_output
    if not plan.parts:
        raise DirectorError("The planner returned no parts.")
    for i, p in enumerate(plan.parts, 1):
        p.part = i
    return plan


def _instructions(focus: str | None, series: SeriesPlan | None, part: PartPlan | None) -> str:
    if series and part:
        total = len(series.parts)
        others = "\n".join(f"  Part {p.part} ({p.role}): {p.title} - {p.focus}" for p in series.parts if p.part != part.part)
        first = (
            "Start with a title_hook."
            if part.part == 1
            else f'Start with a series_card: part {part.part}, total {total}, series_title "{series.series_title}", with a short recap of earlier parts.'
        )
        nxt = (
            f'End with a takeaway_card whose "next" teases part {part.part + 1}.'
            if part.part < total
            else 'End with a takeaway_card with "next": null.'
        )
        return (
            f"This reel is part {part.part} of {total} of the series \"{series.series_title}\".\n"
            f"Role: {part.role}. Title: {part.title}\nTeach: {part.focus}\nCover: " + "; ".join(part.covers) + "\n"
            f"Other parts (do not teach their points):\n{others}\n{first} {nxt}\nCreate the storyboard."
        )
    focus_line = f"Focus on this concept if the source covers it: {focus}\n" if focus else ""
    return f"{focus_line}Create the storyboard."


def review(draft: DraftStoryboard, doc: SourceDoc) -> list[str]:
    """Everything we check locally after a draft: layout, quotes, cues and copyright guardrails."""
    from . import legal
    from .verify import verify

    problems = check_limits(draft)
    sb = to_storyboard(draft, Source(label=doc.label, url=doc.url))
    problems += verify(sb, doc.text).issues
    problems += legal.check(sb, doc.text).issues
    return problems


def direct(
    doc: SourceDoc,
    focus: str | None = None,
    client: anthropic.Anthropic | None = None,
    stats: dict | None = None,
    series: SeriesPlan | None = None,
    part: PartPlan | None = None,
) -> DraftStoryboard:
    """Returns a storyboard that passes the local checks. If `stats` is given, it accumulates
    calls, tokens (including cache reads/writes) and an estimated USD cost."""
    client = client or anthropic.Anthropic()
    stats = _new_stats(stats)
    messages: list = [{"role": "user", "content": [_source_block(doc), {"type": "text", "text": _instructions(focus, series, part)}]}]

    for attempt in range(MAX_REPAIRS + 1):
        response = _call(client, SYSTEM, messages, WireStoryboard, stats)
        draft, problems = from_wire(response.parsed_output)
        if not problems:
            problems = review(draft, doc)
        if not problems:
            return draft
        if attempt == MAX_REPAIRS:
            raise DirectorError("Storyboard still fails checks:\n- " + "\n- ".join(problems))
        # Keep the full assistant turn (including thinking blocks) and ask for a fix.
        messages.append({"role": "assistant", "content": response.content})
        messages.append(
            {"role": "user", "content": "The storyboard fails these checks. Return the full corrected storyboard:\n- " + "\n- ".join(problems)}
        )
    raise AssertionError("unreachable")
