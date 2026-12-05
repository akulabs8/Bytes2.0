import json
from pathlib import Path

from kb import narrate
from kb.narrate import VOICE_POOL, normalize, phrases, pick_voice, _pause_after
from kb.schema import Storyboard

EX = Path(__file__).resolve().parents[2] / "examples"


def _sb(name):
    return Storyboard.model_validate(json.loads((EX / name).read_text()))


def test_normalize():
    assert normalize("af_heart") == "kokoro:af_heart"
    assert normalize("en_US-ryan-high") == "piper:en_US-ryan-high"
    assert normalize("chatterbox") == "chatterbox:expressive"
    assert normalize("kokoro:bm_george") == "kokoro:bm_george"


def test_explicit_voice_wins(monkeypatch):
    monkeypatch.delenv("KB_VOICE", raising=False)
    sb = _sb("netflix-titus/part1.json")
    assert pick_voice(sb) == "chatterbox:expressive"
    assert pick_voice(sb, "am_michael") == "kokoro:am_michael"


def test_pool_pick_is_stable_and_series_share_a_voice(monkeypatch):
    monkeypatch.delenv("KB_VOICE", raising=False)
    monkeypatch.delenv("KB_TTS", raising=False)
    monkeypatch.setattr(narrate, "available", lambda spec: True)
    parts = [_sb(f"netflix-titus/part{i}.json") for i in (1, 2, 3)]
    for p in parts:
        p.voice = None
    picks = {pick_voice(p) for p in parts}
    assert len(picks) == 1 and picks <= set(VOICE_POOL)
    # Different reels spread over the pool.
    titles = [f"Reel {i}" for i in range(40)]
    sb = _sb("consistent-hashing/storyboard.json")
    seen = set()
    for t in titles:
        sb.title, sb.voice, sb.series = t, None, None
        seen.add(pick_voice(sb))
    assert seen == set(VOICE_POOL)


def test_pool_skips_missing_engines(monkeypatch):
    monkeypatch.delenv("KB_VOICE", raising=False)
    monkeypatch.delenv("KB_TTS", raising=False)
    monkeypatch.setattr(narrate, "available", lambda spec: False)
    sb = _sb("consistent-hashing/storyboard.json")
    sb.voice = None
    assert pick_voice(sb).startswith("piper:")


def test_phrases_and_pauses():
    ps = phrases("Here's the thing: it's fast, cheap... and wrong? Yes.")
    assert ps == ["Here's the thing:", "it's fast,", "cheap...", "and wrong?", "Yes."]
    assert _pause_after("cheap...") > _pause_after("and wrong?") > _pause_after("it's fast,")


def test_presenter_loading(tmp_path, monkeypatch):
    from kb.cli import load_presenter

    monkeypatch.delenv("KB_PRESENTER", raising=False)
    example = Path(__file__).resolve().parents[2] / "presenter.example.json"
    p = load_presenter(str(example))
    assert p.avatar.hair == "sweep" and p.avatar.headphones
    assert load_presenter("none") is None
    monkeypatch.setattr("kb.cli.PRESENTER_FILE", tmp_path / "missing.json")
    assert load_presenter(None) is None


def test_cloned_voice_spec(tmp_path, monkeypatch):
    monkeypatch.setattr(narrate, "MY_VOICES_DIR", tmp_path)
    (tmp_path / "me.wav").write_bytes(b"")
    assert normalize("me") == "chatterbox:me"
    assert normalize("someone") == "kokoro:someone"


def test_server_voices_endpoint():
    import pytest

    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from kb.server import app

    r = TestClient(app).get("/api/voices").json()
    assert set(r) == {"pool", "mine", "presenter"}
    assert all(v in VOICE_POOL for v in r["pool"])


def test_presenter_voice_is_used(tmp_path, monkeypatch):
    from kb.schema import Presenter

    monkeypatch.delenv("KB_VOICE", raising=False)
    monkeypatch.setattr(narrate, "MY_VOICES_DIR", tmp_path)
    monkeypatch.setattr(narrate, "chatterbox_ready", lambda: True)
    sb = _sb("consistent-hashing/storyboard.json")
    sb.voice = None
    sb.presenter = Presenter(voice="chatterbox:me")
    assert pick_voice(sb) != "chatterbox:me"  # no sample on this machine: not in the pool
    (tmp_path / "me.wav").write_bytes(b"")
    seen = set()
    for i in range(40):  # with a sample, the presenter's voice joins the rotation
        sb.title, sb.voice = f"Reel {i}", None
        seen.add(pick_voice(sb))
    assert "chatterbox:me" in seen and len(seen) > 1
    assert pick_voice(sb, "kokoro:af_heart") == "kokoro:af_heart"


def test_presenter_only_with_own_voice():
    from kb.narrate import keep_presenter
    from kb.schema import Presenter

    sb = _sb("consistent-hashing/storyboard.json")
    sb.presenter, sb.voice = Presenter(voice="chatterbox:me"), "kokoro:af_heart"
    keep_presenter(sb)
    assert sb.presenter is None
    sb.presenter, sb.voice = Presenter(voice="chatterbox:me"), "chatterbox:me"
    keep_presenter(sb)
    assert sb.presenter is not None
    sb.presenter, sb.voice = Presenter(), "kokoro:af_heart"  # no own voice: shown with any voice
    keep_presenter(sb)
    assert sb.presenter is not None


def test_stage_presenter_copies_photo(tmp_path):
    from kb.cli import stage_presenter
    from kb.schema import Presenter

    photo = tmp_path / "me.png"
    photo.write_bytes(b"png")
    job = tmp_path / "job"
    job.mkdir()
    sb = _sb("consistent-hashing/storyboard.json")
    sb.presenter = Presenter(photo=str(photo))
    stage_presenter(sb, job)
    assert sb.presenter.photo == "presenter.png" and (job / "presenter.png").read_bytes() == b"png"
