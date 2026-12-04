import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from kb import director
from kb.ingest import SourceDoc
from kb.narrate import estimate_captions
from kb.pronounce import speakable
from kb.schema import (
    CodeHighlight,
    CodeSpotlightData,
    DraftScene,
    DraftStoryboard,
    FlowDiagramData,
    FlowNode,
    FlowPacket,
    Source,
    Storyboard,
    TakeawayCardData,
    TitleHookData,
    WireScene,
    WireStoryboard,
    check_limits,
    from_wire,
    to_storyboard,
)
from kb.verify import quote_in_source, verify

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "consistent-hashing" / "storyboard.json"
SOURCE = "Consistent hashing maps both servers and keys onto the same ring. When a server is added, only the keys between it and its predecessor move."


def good_draft() -> DraftStoryboard:
    q = ["only the keys between it and its predecessor move"]
    return DraftStoryboard(
        title="Consistent hashing",
        concept="consistent hashing",
        scenes=[
            DraftScene(template="title_hook", narration="Scaling your cache can break it.", source_quotes=[],
                       title_hook=TitleHookData(headline="Why consistent hashing saves caches")),
            DraftScene(template="code_spotlight", narration="Modulo hashing remaps keys when N changes.", source_quotes=q,
                       code_spotlight=CodeSpotlightData(language="python", code="h = hash(key)\nreturn h % n",
                                                        highlights=[CodeHighlight(startLine=2, endLine=2, cue="modulo")])),
            DraftScene(template="flow_diagram", narration="Each key walks clockwise to a server.", source_quotes=q,
                       flow_diagram=FlowDiagramData(layout="ring",
                                                    nodes=[FlowNode(id="a", label="Server A", kind="server"),
                                                           FlowNode(id="k", label="key:1", kind="key")],
                                                    edges=[], packets=[FlowPacket(path=["k", "a"], cue="clockwise")])),
            DraftScene(template="takeaway_card", narration="Only neighbours move.", source_quotes=q,
                       takeaway_card=TakeawayCardData(takeaway="Adding a server moves only its neighbours' keys.")),
        ],
    )


def test_good_draft_passes_limits():
    assert check_limits(good_draft()) == []


def test_limits_catch_overflow():
    d = good_draft()
    d.scenes[0].title_hook.headline = "one two three four five six seven eight nine"
    d.scenes[1].code_spotlight.code = "\n".join(f"line_{i}" for i in range(15))
    d.scenes[2].flow_diagram.packets[0].path = ["k", "missing"]
    d.scenes[3].takeaway_card = None
    errs = "\n".join(check_limits(d))
    assert "headline has 9 words" in errs
    assert "15 lines" in errs
    assert "packet path" in errs
    assert "payload is missing" in errs


def test_to_storyboard_matches_renderer_contract():
    sb = to_storyboard(good_draft(), Source(label="example.com"))
    dumped = sb.model_dump(by_alias=True, exclude_none=True)
    assert [s["id"] for s in dumped["scenes"]] == ["s1", "s2", "s3", "s4"]
    assert dumped["scenes"][2]["data"]["layout"] == "ring"
    Storyboard.model_validate(dumped)


def test_example_storyboard_validates():
    Storyboard.model_validate(json.loads(EXAMPLE.read_text()))


def test_quote_matching_is_tolerant_but_not_naive():
    assert quote_in_source("only the keys between it and its predecessor move", SOURCE)
    assert quote_in_source("Consistent  hashing maps both servers and keys onto the ring", SOURCE)
    assert not quote_in_source("all keys are rehashed whenever a server joins", SOURCE)


def test_verify_flags_missing_quote_and_bad_cue():
    sb = to_storyboard(good_draft(), Source(label="x"))
    sb.scenes[1].source_quotes.append("a sentence that never appears")
    sb.scenes[1].data["highlights"][0]["cue"] = "nonexistentword"
    issues = "\n".join(verify(sb, SOURCE).issues)
    assert "quote not found" in issues and "nonexistentword" in issues


def test_pronunciation():
    assert speakable("Run kubectl behind nginx") == "Run cube control behind engine x"
    assert speakable("Lookup is O(log n)") == "Lookup is O of log en"


def test_caption_timing_covers_audio():
    caps = estimate_captions("Use kubectl, then relax.", 3.0)
    assert caps[0].startSec == 0
    assert abs(caps[-1].endSec - 3.0) < 0.01
    assert all(a.endSec <= b.startSec + 1e-6 for a, b in zip(caps, caps[1:]))


def to_wire(d: DraftStoryboard) -> WireStoryboard:
    return WireStoryboard(
        title=d.title,
        concept=d.concept,
        scenes=[
            WireScene(template=s.template, narration=s.narration, source_quotes=s.source_quotes,
                      data_json=getattr(s, s.template).model_dump_json(by_alias=True) if getattr(s, s.template) else "{}")
            for s in d.scenes
        ],
    )


def test_wire_roundtrip_and_bad_json_reported():
    draft, problems = from_wire(to_wire(good_draft()))
    assert problems == [] and check_limits(draft) == []
    w = to_wire(good_draft())
    w.scenes[1].data_json = '{"language": "python"'
    w.scenes[2].data_json = '{"layout": "ring"}'
    _, problems = from_wire(w)
    assert "not valid JSON" in problems[0] and "does not match" in problems[1]


class FakeMessages:
    """Stands in for client.beta.messages: first draft is too long, second is fine."""

    def __init__(self, drafts):
        self.drafts = list(drafts)
        self.calls = []

    def parse(self, **kw):
        self.calls.append(kw)
        d = self.drafts.pop(0)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=to_wire(d), content=[{"type": "text", "text": "{}"}])


def test_director_repairs_limit_violations():
    bad = good_draft()
    bad.scenes[0].title_hook.headline = "this headline is far too long for a phone"
    msgs = FakeMessages([bad, good_draft()])
    client = SimpleNamespace(beta=SimpleNamespace(messages=msgs))
    out = director.direct(SourceDoc(text=SOURCE, label="x"), client=client)
    assert check_limits(out) == []
    assert len(msgs.calls) == 2
    second = msgs.calls[1]
    assert second["model"] == "claude-opus-5-5"
    assert "headline has" in second["messages"][-1]["content"]
    assert second["messages"][-2]["role"] == "assistant"


def test_director_surfaces_refusal():
    msgs = SimpleNamespace(parse=lambda **kw: SimpleNamespace(stop_reason="refusal", stop_details=None, parsed_output=None, content=[]))
    client = SimpleNamespace(beta=SimpleNamespace(messages=msgs))
    with pytest.raises(director.DirectorError):
        director.direct(SourceDoc(text=SOURCE, label="x"), client=client)
