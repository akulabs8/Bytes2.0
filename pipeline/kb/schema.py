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

TemplateName = Literal[
    "title_hook", "code_spotlight", "flow_diagram", "split_comparison", "takeaway_card",
    "architecture", "pipeline", "sequence", "layer_stack", "stat", "timeline", "series_card",
]
# Icons map to Lucide icons in renderer/src/templates/icons.tsx.
IconName = Literal[
    "user", "phone", "tv", "browser", "server", "database", "cache", "queue", "cloud", "llm", "service",
    "shield", "chart", "search", "file", "code", "lock", "globe", "container", "cpu", "network", "bell",
    "graph", "gateway", "storage", "clock", "alert", "check", "video", "image", "book", "tool",
]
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
    # v2 templates
    "components": 6,
    "component_label_chars": 14,
    "link_label_chars": 14,
    "steps": 5,
    "step_caption_chars": 28,
    "stages_min": 3,
    "stages": 5,
    "stage_label_chars": 16,
    "detail_words": 6,
    "actors_min": 2,
    "actors": 4,
    "actor_label_chars": 12,
    "messages": 6,
    "message_label_chars": 18,
    "layers_min": 3,
    "layers": 5,
    "layer_label_chars": 20,
    "stat_value_chars": 8,
    "stat_label_words": 8,
    "bars": 4,
    "bar_label_chars": 14,
    "events_min": 3,
    "events": 5,
    "event_time_chars": 9,
    "series_title_words": 6,
    "recap_items": 3,
    "recap_words": 8,
    "next_words": 8,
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
    next: Optional[str] = Field(default=None, description="Series only: teaser for the next part, max 8 words")


# ---------- v2 templates ----------


class ArchComponent(BaseModel):
    id: str
    label: str = Field(description="Max 14 characters")
    icon: IconName
    group: Optional[str] = Field(default=None, description="Optional group name; components in a group get a shared box")


class ArchLink(BaseModel):
    from_: str = Field(alias="from")
    to: str
    label: Optional[str] = None
    dashed: bool = False

    model_config = {"populate_by_name": True}


class ArchStep(BaseModel):
    focus: list[str] = Field(description="Component ids to light up")
    cue: Optional[str] = Field(default=None, description="Narration word that starts this step")
    caption: Optional[str] = Field(default=None, description="Max 28 characters, shown under the diagram")


class ArchitectureData(BaseModel):
    components: list[ArchComponent] = Field(description="2-6 components, laid out in rows in array order")
    links: list[ArchLink]
    steps: list[ArchStep] = Field(description="0-5 highlight steps, in narration order")


class PipelineStage(BaseModel):
    label: str = Field(description="Max 16 characters")
    detail: Optional[str] = Field(default=None, description="Max 6 words")
    icon: IconName
    cue: Optional[str] = None


class PipelineData(BaseModel):
    stages: list[PipelineStage] = Field(description="3-5 stages, top to bottom")


class SeqActor(BaseModel):
    id: str
    label: str = Field(description="Max 12 characters")
    icon: IconName


class SeqMessage(BaseModel):
    from_: str = Field(alias="from")
    to: str
    label: str = Field(description="Max 18 characters")
    cue: Optional[str] = None
    dashed: bool = Field(default=False, description="True for replies or async messages")

    model_config = {"populate_by_name": True}


class SequenceData(BaseModel):
    actors: list[SeqActor] = Field(description="2-4 actors, left to right")
    messages: list[SeqMessage] = Field(description="1-6 messages, top to bottom")


class Layer(BaseModel):
    label: str = Field(description="Max 20 characters")
    note: Optional[str] = Field(default=None, description="Max 6 words")
    cue: Optional[str] = None


class LayerStackData(BaseModel):
    layers: list[Layer] = Field(description="3-5 layers, top layer first")


class StatBar(BaseModel):
    label: str = Field(description="Max 14 characters")
    value: float = Field(description="Numeric value that sets the bar length")
    display: str = Field(description="How the value reads, max 9 characters, e.g. '4 hrs'")


class StatData(BaseModel):
    value: str = Field(description="The hero number, max 8 characters, e.g. '137', '~4 hrs', '3x'")
    label: str = Field(description="What it measures, max 8 words")
    bars: list[StatBar] = Field(default_factory=list, description="0-4 bars comparing values from the source")


class TimelineEvent(BaseModel):
    time: str = Field(description="Max 9 characters, e.g. '0:00', '+2 hrs', '2019'")
    label: str = Field(description="Max 6 words")
    cue: Optional[str] = None


class TimelineData(BaseModel):
    events: list[TimelineEvent] = Field(description="3-5 events, in order")


class SeriesCardData(BaseModel):
    part: int
    total: int
    series_title: str = Field(description="Max 6 words")
    heading: str = Field(description="This part's headline, max 8 words")
    recap: list[str] = Field(default_factory=list, description="0-3 'previously' points, max 8 words each")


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
    architecture: Optional[ArchitectureData] = None
    pipeline: Optional[PipelineData] = None
    sequence: Optional[SequenceData] = None
    layer_stack: Optional[LayerStackData] = None
    stat: Optional[StatData] = None
    timeline: Optional[TimelineData] = None
    series_card: Optional[SeriesCardData] = None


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
    "architecture": ArchitectureData,
    "pipeline": PipelineData,
    "sequence": SequenceData,
    "layer_stack": LayerStackData,
    "stat": StatData,
    "timeline": TimelineData,
    "series_card": SeriesCardData,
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
    voice: Optional[str] = Field(default=None, description="Overrides the reel voice for this scene, e.g. for a two-voice reel")


class Source(BaseModel):
    label: str
    url: Optional[str] = None


class Theme(BaseModel):
    accent: Optional[str] = None
    watermark: Optional[bool] = None
    music: Optional[str] = Field(default=None, description="Background bed, relative to the job dir; ducked under the voice")


class SeriesInfo(BaseModel):
    id: str
    title: str
    part: int
    total: int


class Avatar(BaseModel):
    """A cartoon presenter drawn in code (renderer/src/Presenter.tsx). Colours are CSS hex."""
    skin: str = "#C68863"
    hair: Literal["short", "sweep", "medium", "long", "curly", "bun", "buzz", "bald"] = "short"
    hair_color: str = "#1F1A17"
    eyes: str = "#3B2A20"
    glasses: Optional[Literal["round", "square"]] = None
    beard: Optional[Literal["stubble", "short", "full"]] = None
    mustache: bool = False
    brows: Literal["normal", "thick"] = "normal"
    face: Literal["round", "oval"] = "round"
    eye_shape: Literal["round", "almond"] = "round"
    expression: Literal["smile", "smirk"] = "smile"
    headphones: bool = False
    outfit: Literal["tee", "hoodie", "zip_hoodie", "shirt", "kurta"] = "hoodie"
    outfit_color: Optional[str] = Field(default=None, description="Defaults to the reel accent")


class Presenter(BaseModel):
    name: Optional[str] = Field(default=None, description="Shown on a small name tag in the first scene")
    avatar: Avatar = Field(default_factory=Avatar)
    photo: Optional[str] = Field(default=None, description="Cut-out PNG of the presenter (transparent background); used instead of the cartoon. A path on disk in presenter.json; relative to the job dir in a rendered storyboard")
    voice: Optional[str] = Field(default=None, description="The presenter's own voice, e.g. 'chatterbox:me'; used when the reel has no explicit voice")


class Storyboard(BaseModel):
    version: Literal[1] = 1
    title: str
    source: Source
    theme: Optional[Theme] = None
    series: Optional[SeriesInfo] = None
    voice: Optional[str] = Field(default=None, description="e.g. 'kokoro:af_heart', 'chatterbox:expressive'; picked from the pool when empty")
    presenter: Optional[Presenter] = Field(default=None, description="Cartoon teacher in the corner; none when empty")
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
    if n and draft.scenes[0].template not in ("title_hook", "series_card"):
        errs.append("The first scene must be a title_hook (or a series_card for part 2 onwards).")
    if n and draft.scenes[-1].template != "takeaway_card":
        errs.append("The last scene must be a takeaway_card.")
    for i in range(1, n):
        if draft.scenes[i].template == draft.scenes[i - 1].template:
            errs.append(f"Scenes {i} and {i + 1} both use {draft.scenes[i].template}; vary the visuals.")
    from collections import Counter

    for tpl, count in Counter(s.template for s in draft.scenes).items():
        if tpl not in ("title_hook", "takeaway_card", "series_card") and count > 2:
            errs.append(f"{tpl} is used {count} times; use it at most twice.")
    for i, s in enumerate(draft.scenes, 1):
        p = payload(s)
        where = f"Scene {i} ({s.template})"
        if p is None:
            errs.append(f"{where}: the '{s.template}' payload is missing.")
            continue
        if _words(s.narration) > L["narration_words"]:
            errs.append(f"{where}: narration has {_words(s.narration)} words, max {L['narration_words']}.")
        if s.template not in ("title_hook", "series_card") and not s.source_quotes:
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
        if isinstance(p, TakeawayCardData):
            if _words(p.takeaway) > L["takeaway_words"]:
                errs.append(f"{where}: takeaway has {_words(p.takeaway)} words, max {L['takeaway_words']}.")
            if p.next and _words(p.next) > L["next_words"]:
                errs.append(f"{where}: 'next' teaser is longer than {L['next_words']} words.")
        errs += _check_v2(p, where)
    return errs


def _too_long(errs: list[str], where: str, what: str, text: Optional[str], chars: int | None = None, words: int | None = None) -> None:
    if not text:
        return
    if chars is not None and len(text) > chars:
        errs.append(f"{where}: {what} '{text}' is longer than {chars} characters.")
    elif words is not None and _words(text) > words:
        errs.append(f"{where}: {what} '{text}' is longer than {words} words.")


def _count(errs: list[str], where: str, what: str, n: int, lo: int, hi: int) -> None:
    if not lo <= n <= hi:
        errs.append(f"{where}: use {lo}-{hi} {what} (got {n}).")


def _check_v2(p, where: str) -> list[str]:
    L, errs = LIMITS, []
    if isinstance(p, ArchitectureData):
        ids = {c.id for c in p.components}
        _count(errs, where, "components", len(p.components), 2, L["components"])
        _count(errs, where, "steps", len(p.steps), 0, L["steps"])
        for c in p.components:
            _too_long(errs, where, "component label", c.label, chars=L["component_label_chars"])
        for ln in p.links:
            if ln.from_ not in ids or ln.to not in ids:
                errs.append(f"{where}: link {ln.from_}->{ln.to} references an unknown component.")
            _too_long(errs, where, "link label", ln.label, chars=L["link_label_chars"])
        for st in p.steps:
            if not st.focus or any(x not in ids for x in st.focus):
                errs.append(f"{where}: step focus {st.focus} must list existing component ids.")
            _too_long(errs, where, "step caption", st.caption, chars=L["step_caption_chars"])
    elif isinstance(p, PipelineData):
        _count(errs, where, "stages", len(p.stages), L["stages_min"], L["stages"])
        for st in p.stages:
            _too_long(errs, where, "stage label", st.label, chars=L["stage_label_chars"])
            _too_long(errs, where, "stage detail", st.detail, words=L["detail_words"])
    elif isinstance(p, SequenceData):
        ids = {a.id for a in p.actors}
        _count(errs, where, "actors", len(p.actors), L["actors_min"], L["actors"])
        _count(errs, where, "messages", len(p.messages), 1, L["messages"])
        for a in p.actors:
            _too_long(errs, where, "actor label", a.label, chars=L["actor_label_chars"])
        for m in p.messages:
            if m.from_ not in ids or m.to not in ids or m.from_ == m.to:
                errs.append(f"{where}: message {m.from_}->{m.to} must join two different known actors.")
            _too_long(errs, where, "message label", m.label, chars=L["message_label_chars"])
    elif isinstance(p, LayerStackData):
        _count(errs, where, "layers", len(p.layers), L["layers_min"], L["layers"])
        for ly in p.layers:
            _too_long(errs, where, "layer label", ly.label, chars=L["layer_label_chars"])
            _too_long(errs, where, "layer note", ly.note, words=L["detail_words"])
    elif isinstance(p, StatData):
        _too_long(errs, where, "stat value", p.value, chars=L["stat_value_chars"])
        _too_long(errs, where, "stat label", p.label, words=L["stat_label_words"])
        _count(errs, where, "bars", len(p.bars), 0, L["bars"])
        for b in p.bars:
            _too_long(errs, where, "bar label", b.label, chars=L["bar_label_chars"])
            _too_long(errs, where, "bar display", b.display, chars=L["metric_value_chars"])
            if b.value < 0:
                errs.append(f"{where}: bar '{b.label}' has a negative value.")
    elif isinstance(p, TimelineData):
        _count(errs, where, "events", len(p.events), L["events_min"], L["events"])
        for ev in p.events:
            _too_long(errs, where, "event time", ev.time, chars=L["event_time_chars"])
            _too_long(errs, where, "event label", ev.label, words=L["detail_words"])
    elif isinstance(p, SeriesCardData):
        if not 1 <= p.part <= p.total:
            errs.append(f"{where}: part {p.part} of {p.total} is not valid.")
        _too_long(errs, where, "series title", p.series_title, words=L["series_title_words"])
        _too_long(errs, where, "heading", p.heading, words=L["headline_words"])
        _count(errs, where, "recap points", len(p.recap), 0, L["recap_items"])
        for r in p.recap:
            _too_long(errs, where, "recap point", r, words=L["recap_words"])
    return errs


def to_storyboard(draft: DraftStoryboard, source: Source, theme: Theme | None = None) -> Storyboard:
    scenes = []
    for i, s in enumerate(draft.scenes, 1):
        data = payload(s).model_dump(by_alias=True)
        scenes.append(
            Scene(id=f"s{i}", template=s.template, narration=s.narration, data=data, source_quotes=s.source_quotes)
        )
    return Storyboard(title=draft.title, source=source, theme=theme, scenes=scenes)


# ---------- Series planning ----------

PartRole = Literal["problem", "options", "solution", "deep_dive", "results"]


class PartPlan(BaseModel):
    part: int
    role: PartRole = Field(description="What this part does in the arc: problem first, then options/solution, then results")
    title: str = Field(description="Reel title, max 10 words")
    focus: str = Field(description="The one concept this part teaches, in a sentence")
    covers: list[str] = Field(description="2-4 specific points from the source this part explains")


class SeriesPlan(BaseModel):
    series_title: str = Field(description="Max 6 words, shown on every part")
    parts: list[PartPlan]
