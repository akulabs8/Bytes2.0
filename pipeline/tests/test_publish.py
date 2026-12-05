import json

import pytest

from kb import publish
from kb.publish import PublishError, Response


class FakeHttp:
    """Records calls and answers from a list of (match, response) rules."""

    def __init__(self, rules):
        self.rules = rules
        self.calls = []

    def __call__(self, method, url, params=None, data=None, headers=None, timeout=300):
        self.calls.append((method, url, params, data, headers))
        for match, resp in self.rules:
            if match(method, url, params, data):
                return resp() if callable(resp) else resp
        raise AssertionError(f"unexpected {method} {url}")


def ok(body=None, headers=None):
    return Response(200, headers or {}, json.dumps(body or {}).encode())


def test_shorts_title_adds_tag_and_fits():
    assert publish.shorts_title("Why  caching works") == "Why caching works #Shorts"
    assert publish.shorts_title("Already #shorts") == "Already #shorts"
    long = publish.shorts_title("x" * 200)
    assert len(long) <= 100 and long.endswith(" #Shorts")


def test_youtube_resumable_upload(tmp_path, monkeypatch):
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "cid")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "sec")
    monkeypatch.setattr(publish, "TOKEN_DIR", tmp_path)
    (tmp_path / "youtube.json").write_text(json.dumps({"refresh_token": "r", "channel": "Me"}))
    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"video")
    http = FakeHttp([
        (lambda m, u, p, d: u == publish.YT_TOKEN, ok({"access_token": "at"})),
        (lambda m, u, p, d: m == "POST" and u == publish.YT_UPLOAD, ok(headers={"location": "https://up/1"})),
        (lambda m, u, p, d: m == "PUT" and u == "https://up/1", ok({"id": "abc", "status": {"privacyStatus": "private"}})),
    ])
    res = publish.post_youtube(mp4, "Hook", "desc", "public", http=http)
    assert res == {"id": "abc", "url": "https://youtube.com/shorts/abc", "privacy": "private"}
    meta = json.loads(http.calls[1][3])
    assert meta["snippet"]["title"] == "Hook #Shorts" and meta["status"]["privacyStatus"] == "public"
    assert http.calls[1][4]["x-upload-content-length"] == "5"
    assert http.calls[2][3] == b"video"


def test_youtube_requires_connection(tmp_path, monkeypatch):
    monkeypatch.setenv("YOUTUBE_CLIENT_ID", "cid")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "sec")
    monkeypatch.setattr(publish, "TOKEN_DIR", tmp_path)
    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"v")
    with pytest.raises(PublishError, match="not connected"):
        publish.post_youtube(mp4, "t", "d", http=FakeHttp([]))


def test_instagram_container_upload_poll_publish(tmp_path, monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGtoken")
    monkeypatch.delenv("IG_USER_ID", raising=False)
    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"video")
    statuses = iter(["IN_PROGRESS", "FINISHED"])
    host = "https://graph.instagram.com/v24.0"
    http = FakeHttp([
        (lambda m, u, p, d: u == f"{host}/me", ok({"user_id": "42", "username": "kb"})),
        (lambda m, u, p, d: u == f"{host}/42/media", ok({"id": "c1"})),
        (lambda m, u, p, d: "rupload.facebook.com" in u, ok({"success": True})),
        (lambda m, u, p, d: u == f"{host}/c1", lambda: ok({"status_code": next(statuses)})),
        (lambda m, u, p, d: u == f"{host}/42/media_publish", ok({"id": "m9"})),
        (lambda m, u, p, d: u == f"{host}/m9", ok({"permalink": "https://instagram.com/reel/x"})),
    ])
    res = publish.post_instagram(mp4, "caption", http=http, sleep=lambda s: None)
    assert res == {"id": "m9", "url": "https://instagram.com/reel/x"}
    upload = next(c for c in http.calls if "rupload" in c[1])
    assert upload[1] == "https://rupload.facebook.com/ig-api-upload/v24.0/c1"
    assert upload[4]["authorization"] == "OAuth IGtoken" and upload[4]["file_size"] == "5"
    assert b"media_type=REELS" in http.calls[1][3]


def test_instagram_processing_error(tmp_path, monkeypatch):
    monkeypatch.setenv("IG_ACCESS_TOKEN", "IGtoken")
    monkeypatch.setenv("IG_USER_ID", "42")
    mp4 = tmp_path / "reel.mp4"
    mp4.write_bytes(b"v")
    host = "https://graph.instagram.com/v24.0"
    http = FakeHttp([
        (lambda m, u, p, d: u == f"{host}/42", ok({"username": "kb"})),
        (lambda m, u, p, d: u == f"{host}/42/media", ok({"id": "c1"})),
        (lambda m, u, p, d: "rupload" in u, ok()),
        (lambda m, u, p, d: u == f"{host}/c1", ok({"status_code": "ERROR", "status": "bad codec"})),
    ])
    with pytest.raises(PublishError, match="bad codec"):
        publish.post_instagram(mp4, "c", http=http, sleep=lambda s: None)


def test_default_copy_from_sample():
    from pathlib import Path

    from kb.schema import Storyboard

    sb = Storyboard.model_validate_json(
        (Path(__file__).resolve().parents[2] / "examples/consistent-hashing/storyboard.json").read_text()
    )
    copy = publish.default_copy(sb)
    assert copy["title"] and "Source:" in copy["caption"]


def _sample():
    from pathlib import Path

    from kb.schema import Storyboard

    return Storyboard.model_validate_json(
        (Path(__file__).resolve().parents[2] / "examples/consistent-hashing/storyboard.json").read_text()
    )


def test_app_record_timeline_and_topic():
    from kb import appstore

    sb = _sample()
    row = appstore.record(sb, "ch", checked=6, found=6, poster=True)
    assert row["topic"] == "System Design" and row["video_path"] == "ch/reel.mp4" and row["poster_path"] == "ch/poster.jpg"
    assert row["scenes"][0]["start"] == 0 and all(a["end"] == b["start"] for a, b in zip(row["scenes"], row["scenes"][1:]))
    assert row["scenes"][2]["quotes"] and row["quotes_found"] == 6


def test_app_publish_uploads_then_upserts(tmp_path, monkeypatch):
    from kb import appstore

    monkeypatch.setenv("SUPABASE_URL", "https://p.supabase.co/")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "svc")
    (tmp_path / "reel.mp4").write_bytes(b"mp4")
    (tmp_path / "poster.jpg").write_bytes(b"jpg")
    http = FakeHttp([(lambda m, u, p, d: True, ok())])
    res = appstore.publish(tmp_path, _sample(), rid="ch", http=http)
    urls = [c[1] for c in http.calls]
    assert urls == [
        "https://p.supabase.co/storage/v1/object/reels/ch/reel.mp4",
        "https://p.supabase.co/storage/v1/object/reels/ch/poster.jpg",
        "https://p.supabase.co/rest/v1/reels",
    ]
    assert http.calls[0][4]["x-upsert"] == "true" and http.calls[0][4]["apikey"] == "svc"
    assert "authorization" not in http.calls[0][4]  # non-JWT keys go in apikey only
    assert http.calls[2][2] == {"on_conflict": "id"} and "merge-duplicates" in http.calls[2][4]["prefer"]
    assert json.loads(http.calls[2][3])["id"] == "ch"
    assert res["url"].endswith("/storage/v1/object/public/reels/ch/reel.mp4")


def test_app_publish_needs_config(tmp_path, monkeypatch):
    from kb import appstore

    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_SERVICE_ROLE_KEY", raising=False)
    with pytest.raises(PublishError, match="SUPABASE_URL"):
        appstore.publish(tmp_path, _sample(), http=FakeHttp([]))


def test_app_record_draft_is_hidden():
    from kb import appstore

    assert appstore.record(_sample(), "ch")["published"] is True
    assert appstore.record(_sample(), "ch", published=False)["published"] is False


def test_app_auth_headers():
    from kb.appstore import _auth

    assert _auth("eyJhbGciOi.x.y") == {"apikey": "eyJhbGciOi.x.y", "authorization": "Bearer eyJhbGciOi.x.y"}
    assert _auth("sb_secret_abc") == {"apikey": "sb_secret_abc"}
