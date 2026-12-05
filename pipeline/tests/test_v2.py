"""Series, v2 templates, legal guardrails and the Kokoro caption splitter."""

import json
from pathlib import Path
from types import SimpleNamespace

from kb import director, legal
from kb.ingest import SourceDoc
from kb.narrate import sentences
from kb.schema import (
    PAYLOAD_MODELS,
    DraftScene,
    DraftStoryboard,
    PartPlan,
    SeriesPlan,
    Source,
    Storyboard,
    check_limits,
    to_storyboard,
)

ROOT = Path(__file__).resolve().parents[2]
from test_pipeline import SOURCE, good_draft, to_wire  # noqa: E402


def _draft_from(sb: Storyboard) -> DraftStoryboard:
    scenes = []
    for s in sb.scenes:
        d = DraftScene(template=s.template, narration=s.narration, source_quotes=s.source_quotes)
        setattr(d, s.template, PAYLOAD_MODELS[s.template].model_validate(s.data))
        scenes.append(d)
    return DraftStoryboard(title=sb.title, concept="x", scenes=scenes)


def test_netflix_series_examples_fit_and_are_numbered():
    for i in (1, 2, 3):
        sb = Storyboard.model_validate_json((ROOT / f"examples/netflix-titus/part{i}.json").read_text())
        assert sb.series and sb.series.part == i and sb.series.total == 3
        assert check_limits(_draft_from(sb)) == []
        assert legal.check(sb, None).ok
        first = sb.scenes[0]
        assert first.template == ("title_hook" if i == 1 else "series_card")


def test_v2_limits_catch_overflow():
    sb = Storyboard.model_validate_json((ROOT / "examples/netflix-titus/part2.json").read_text())
    d = _draft_from(sb)
    d.scenes[3].architecture.components[0].label = "A very long component label"
    d.scenes[3].architecture.steps[0].focus = ["nope"]
    d.scenes[1].layer_stack.layers = d.scenes[1].layer_stack.layers[:2]
    errs = " | ".join(check_limits(d))
    assert "component label" in errs and "step focus" in errs and "use 3-5 layers" in errs


def test_legal_flags_long_quotes_and_copied_narration():
    src = "The quick brown fox jumps over the lazy dog while the cat sleeps soundly on the warm mat today."
    sb = to_storyboard(good_draft(), Source(label="x"))
    sb.scenes[1].narration = "So the quick brown fox jumps over the lazy dog while it sleeps."
    sb.scenes[2].source_quotes = [" ".join(["word"] * 30)]
    r = legal.check(sb, src)
    text = " | ".join(r.issues)
    assert "copies the source verbatim" in text and "the quick brown fox jumps over the lazy dog" in text
    assert "30 words" in text
    sb.source.label = ""
    assert any("credit" in i for i in legal.check(sb, None).issues)


def test_sentences_split_keeps_punctuation():
    assert sentences("One. Two? Three; four!") == ["One.", "Two?", "Three;", "four!"]
    assert sentences("no stop") == ["no stop"]


class Recorder:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = []

    def parse(self, **kw):
        self.calls.append(kw)
        out = self.outputs.pop(0)
        usage = SimpleNamespace(input_tokens=100, output_tokens=50, cache_creation_input_tokens=0 if len(self.calls) > 1 else 900,
                                cache_read_input_tokens=900 if len(self.calls) > 1 else 0)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=out, content=[], usage=usage)


def test_series_plan_and_part_prompts_share_cached_source():
    plan = SeriesPlan(series_title="Hashing rings", parts=[
        PartPlan(part=9, role="problem", title="Why modulo breaks", focus="modulo remaps keys", covers=["remap"]),
        PartPlan(part=9, role="solution", title="The ring", focus="the ring", covers=["clockwise"]),
    ])
    part2 = good_draft()
    rec = Recorder([plan, to_wire(good_draft()), to_wire(part2)])
    client = SimpleNamespace(beta=SimpleNamespace(messages=rec))
    doc = SourceDoc(text=SOURCE, label="x")
    stats: dict = {}
    got = director.plan_series(doc, parts=2, client=client, stats=stats)
    assert [p.part for p in got.parts] == [1, 2]
    for p in got.parts:
        director.direct(doc, client=client, stats=stats, series=got, part=p)
    src_blocks = [c["messages"][0]["content"][0] for c in rec.calls]
    assert all(b == src_blocks[0] and b["cache_control"] == {"type": "ephemeral"} for b in src_blocks)
    assert all(c["system"][0]["cache_control"] == {"type": "ephemeral"} for c in rec.calls)
    p2 = rec.calls[2]["messages"][0]["content"][1]["text"]
    assert "part 2 of 2" in p2 and "series_card" in p2 and '"next": null' in p2
    assert stats["calls"] == 3 and stats["cache_read_tokens"] == 1800
    assert abs(stats["usd"] - (300 * 4 + 150 * 20 + 900 * 5 + 1800 * 0.2) / 1e6) < 1e-9


def test_director_repairs_unverified_quotes():
    bad = good_draft()
    bad.scenes[1].source_quotes = ["this sentence is nowhere in the source text"]
    rec = Recorder([to_wire(bad), to_wire(good_draft())])
    client = SimpleNamespace(beta=SimpleNamespace(messages=rec))
    director.direct(SourceDoc(text=SOURCE, label="x"), client=client)
    assert len(rec.calls) == 2 and "quote not found" in rec.calls[1]["messages"][-1]["content"]


def test_app_record_carries_series():
    from kb import appstore

    sb = Storyboard.model_validate_json((ROOT / "examples/netflix-titus/part2.json").read_text())
    row = appstore.record(sb, "titus-2")
    assert (row["series_id"], row["series_part"], row["series_total"]) == ("netflix-titus", 2, 3)
    assert "series_id" not in appstore.record(to_storyboard(good_draft(), Source(label="x")), "y")
