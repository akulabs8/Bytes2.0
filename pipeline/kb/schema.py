"""Storyboard contract. Mirrors renderer/src/types.ts; keep both in sync.

Two layers:
* ``Draft*`` models are what Claude fills in (flat, one optional payload per
  template, plus source quotes for grounding).
* ``Storyboard`` is what the renderer consumes.

Hard layout limits live in ``check_limits`` so violations can be fed back to
the model instead of overflowing on a phone screen.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, Field

TemplateName = Literal["title_hook", "code_spotlight", "flow_diagram", "split_comparison", "takeaway_card"]
NodeKind = Literal["client", "server", "cache", "database", "queue", "key", "service"]
BadgeName = Literal["bottleneck", "optimized", "neutral"]

LIMITS = {
    "headline_words": 8,
    "code_lines": 12,
    "code_line_chars": 40,
    "nodes": 5,
    "node_label_words": 3,
    "node_label_chars": 12,
    "metrics_per_side": 3,
    "points_per_side": 3,
    "takeaway_words": 22,
    "side_title_words": 3,
    "side_title_chars": 18,
    "point_words": 6,
    "metric_value_chars": 9,
    "narration_words": 45,
    "scenes_min": 4,
    "scenes_max": 7,
}


class Caption(BaseModel):
    text: str
    startSec: float
    endSec: float


class SceneAudio(BaseModel):
    src: str
    durationSec: float


class TitleHookData(BaseModel):
    headline: str = Field(description="Bold hook, max 8 words")
    kicker: Optional[str] = Field(default=None, description="Short topic label, e.g. 'System Design'")


class CodeHighlight(BaseModel):
    startLine: int = Field(description="1-based first line to highlight")
    endLine: int = Field(description="1-based last line to highlight (inclusive)")
    cue: Optional[str] = Field(default=None, description="A single word from this scene's narration; the highlight starts when it is spoken")
    note: Optional[str] = Field(default=None, description="Callout under the code, max 7 words")


class CodeSpotlightData(BaseModel):
    language: str = Field(description="Prism language id, e.g. python, go, typescript, sql, bash")
    filename: Optional[str] = None
    code: str = Field(description="Max 12 lines, max 40 characters per line")
    highlights: list[CodeHighlight]


class FlowNode(BaseModel):
    id: str
    label: str = Field(description="Max 3 words, max 12 characters")
    kind: NodeKind


class FlowEdge(BaseModel):
    from_: str = Field(alias="from")
    to: str
    label: Optional[str] = None

    model_config = {"populate_by_name": True}


class FlowPacket(BaseModel):
    path: list[str] = Field(description="Node ids the packet travels through, in order")
    cue: Optional[str] = Field(default=None, description="A single word from the narration that launches this packet")
    label: Optional[str] = Field(default=None, description="Short caption shown while the packet moves")


class FlowDiagramData(BaseModel):
    layout: Literal["vertical", "ring"] = Field(description="'ring' for hash rings / cyclic structures, else 'vertical' (nodes top to bottom in array order)")
    nodes: list[FlowNode]
    edges: list[FlowEdge]
    packets: list[FlowPacket]


class Metric(BaseModel):
    label: str
    value: str = Field(description="Short number-like value, e.g. '~80%', '3x', '12 ms'")


class ComparisonSide(BaseModel):
    title: str = Field(description="1-2 words")
    badge: BadgeName
    points: list[str] = Field(description="1-3 points, max 6 words each")
    metrics: list[Metric] = Field(description="0-3 metrics; only numbers stated in or directly derivable from the source")


class SplitComparisonData(BaseModel):
    top: ComparisonSide
    bottom: ComparisonSide


class TakeawayCardData(BaseModel):
    takeaway: str = Field(description="One-sentence mental model, max 22 words")


# ---------- What Claude produces ----------


class DraftScene(BaseModel):
    template: TemplateName
    narration: str = Field(description="Spoken voiceover for this scene, max 45 words, plain conversational English")
    source_quotes: list[str] = Field(description="Verbatim snippets (5-25 words) copied from the source that support the claims in this scene. Empty only for the title hook.")
    title_hook: Optional[TitleHookData] = None
    code_spotlight: Optional[CodeSpotlightData] = None
    flow_diagram: Optional[FlowDiagramData] = None
    split_comparison: Optional[SplitComparisonData] = None
    takeaway_card: Optional[TakeawayCardData] = None


class DraftStoryboard(BaseModel):
    title: str
    concept: str = Field(description="The single teachable concept this reel covers")
    scenes: list[DraftScene]


# ---------- Wire format for the structured-output call ----------
# Nesting five optional payload models inside one schema makes the constrained
# grammar too large for the API, so the payload travels as a JSON string and is
# validated locally (errors go back to Claude in the repair loop).

PAYLOAD_MODELS: dict[str, type[BaseModel]] = {
    "title_hook": TitleHookData,
    "code_spotlight": CodeSpotlightData,
    "flow_diagram": FlowDiagramData,
    "split_comparison": SplitComparisonData,
    "takeaway_card": TakeawayCardData,
}


class WireScene(BaseModel):
    template: TemplateName
    narration: str = Field(description="Spoken voiceover for this scene")
    source_quotes: list[str] = Field(description="Verbatim snippets copied from the source")
    data_json: str = Field(description="The template payload as a JSON object string")


class WireStoryboard(BaseModel):
    title: str
    concept: str
    scenes: list[WireScene]


def from_wire(wire: WireStoryboard) -> tuple[DraftStoryboard, list[str]]:
    """Parse each scene's data_json into its typed payload; return problems for repair."""
    import json

    from pydantic import ValidationError

    scenes, problems = [], []
    for i, ws in enumerate(wire.scenes, 1):
        scene = DraftScene(template=ws.template, narration=ws.narration, source_quotes=ws.source_quotes)
        try:
            payload_obj = PAYLOAD_MODELS[ws.template].model_validate(json.loads(ws.data_json))
            setattr(scene, ws.template, payload_obj)
        except json.JSONDecodeError as e:
            problems.append(f"Scene {i} ({ws.template}): data_json is not valid JSON ({e.msg} at char {e.pos}).")
        except ValidationError as e:
            errs = "; ".join(f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()[:5])
            problems.append(f"Scene {i} ({ws.template}): data_json does not match the template shape ({errs}).")
        scenes.append(scene)
    return DraftStoryboard(title=wire.title, concept=wire.concept, scenes=scenes), problems


# ---------- What the renderer consumes ----------


class Scene(BaseModel):
    id: str
    template: TemplateName
    narration: str
    data: dict
    audio: Optional[SceneAudio] = None
    captions: Optional[list[Caption]] = None
    source_quotes: list[str] = Field(default_factory=list)


class Source(BaseModel):
    label: str
    url: Optional[str] = None


class Theme(BaseModel):
    accent: Optional[str] = None
    watermark: Optional[bool] = None


class Storyboard(BaseModel):
    version: Literal[1] = 1
    title: str
    source: Source
    theme: Optional[Theme] = None
    scenes: list[Scene]


def _words(s: str) -> int:
    return len(s.split())


def payload(scene: DraftScene):
    return getattr(scene, scene.template)


def check_limits(draft: DraftStoryboard) -> list[str]:
    """Return human-readable violations; empty means the layout will fit."""
    L = LIMITS
    errs: list[str] = []
    n = len(draft.scenes)
    if not L["scenes_min"] <= n <= L["scenes_max"]:
        errs.append(f"Use {L['scenes_min']}-{L['scenes_max']} scenes (got {n}).")
    if n and draft.scenes[0].template != "title_hook":
        errs.append("The first scene must be a title_hook.")
    if n and draft.scenes[-1].template != "takeaway_card":
        errs.append("The last scene must be a takeaway_card.")
    for i in range(1, n):
        if draft.scenes[i].template == draft.scenes[i - 1].template:
            errs.append(f"Scenes {i} and {i + 1} both use {draft.scenes[i].template}; vary the visuals.")
    from collections import Counter

    for tpl, count in Counter(s.template for s in draft.scenes).items():
        if tpl not in ("title_hook", "takeaway_card") and count > 2:
            errs.append(f"{tpl} is used {count} times; use it at most twice.")
    for i, s in enumerate(draft.scenes, 1):
        p = payload(s)
        where = f"Scene {i} ({s.template})"
        if p is None:
            errs.append(f"{where}: the '{s.template}' payload is missing.")
            continue
        if _words(s.narration) > L["narration_words"]:
            errs.append(f"{where}: narration has {_words(s.narration)} words, max {L['narration_words']}.")
        if s.template != "title_hook" and not s.source_quotes:
            errs.append(f"{where}: add at least one verbatim source quote.")
        if isinstance(p, TitleHookData) and _words(p.headline) > L["headline_words"]:
            errs.append(f"{where}: headline has {_words(p.headline)} words, max {L['headline_words']}.")
        if isinstance(p, CodeSpotlightData):
            lines = p.code.rstrip("\n").split("\n")
            if len(lines) > L["code_lines"]:
                errs.append(f"{where}: code has {len(lines)} lines, max {L['code_lines']}.")
            long = [k + 1 for k, ln in enumerate(lines) if len(ln) > L["code_line_chars"]]
            if long:
                errs.append(f"{where}: lines {long} exceed {L['code_line_chars']} characters; shorten names or wrap.")
            for h in p.highlights:
                if not (1 <= h.startLine <= h.endLine <= len(lines)):
                    errs.append(f"{where}: highlight {h.startLine}-{h.endLine} is outside lines 1-{len(lines)}.")
        if isinstance(p, FlowDiagramData):
            ids = {nd.id for nd in p.nodes}
            if len(p.nodes) > L["nodes"]:
                errs.append(f"{where}: {len(p.nodes)} nodes, max {L['nodes']}.")
            for nd in p.nodes:
                if _words(nd.label) > L["node_label_words"] or len(nd.label) > L["node_label_chars"]:
                    errs.append(f"{where}: node label '{nd.label}' is too long (max {L['node_label_words']} words / {L['node_label_chars']} chars).")
            for e in p.edges:
                if e.from_ not in ids or e.to not in ids:
                    errs.append(f"{where}: edge {e.from_}->{e.to} references an unknown node.")
            for pk in p.packets:
                if len(pk.path) < 2 or any(x not in ids for x in pk.path):
                    errs.append(f"{where}: packet path {pk.path} must list 2+ existing node ids.")
        if isinstance(p, SplitComparisonData):
            for side in (p.top, p.bottom):
                if len(side.metrics) > L["metrics_per_side"] or len(side.points) > L["points_per_side"]:
                    errs.append(f"{where}: '{side.title}' has too many points/metrics (max 3 each).")
                if _words(side.title) > L["side_title_words"] or len(side.title) > L["side_title_chars"]:
                    errs.append(f"{where}: side title '{side.title}' is too long (max {L['side_title_words']} words / {L['side_title_chars']} chars).")
                for pt in side.points:
                    if _words(pt) > L["point_words"]:
                        errs.append(f"{where}: point '{pt}' has more than {L['point_words']} words.")
                for m in side.metrics:
                    if len(m.value) > L["metric_value_chars"]:
                        errs.append(f"{where}: metric value '{m.value}' is longer than {L['metric_value_chars']} characters.")
        if isinstance(p, TakeawayCardData) and _words(p.takeaway) > L["takeaway_words"]:
            errs.append(f"{where}: takeaway has {_words(p.takeaway)} words, max {L['takeaway_words']}.")
    return errs


def to_storyboard(draft: DraftStoryboard, source: Source, theme: Theme | None = None) -> Storyboard:
    scenes = []
    for i, s in enumerate(draft.scenes, 1):
        data = payload(s).model_dump(by_alias=True)
        scenes.append(
            Scene(id=f"s{i}", template=s.template, narration=s.narration, data=data, source_quotes=s.source_quotes)
        )
    return Storyboard(title=draft.title, source=source, theme=theme, scenes=scenes)
