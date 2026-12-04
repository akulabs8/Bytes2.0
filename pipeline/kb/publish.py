"""Post a finished reel to YouTube Shorts and Instagram Reels.

Credentials stay on this machine:
  YouTube    YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET (a Google OAuth "Web application"
             client). Connect once in the Studio; the refresh token is kept in
             .cache/publish/youtube.json (gitignored).
  Instagram  IG_ACCESS_TOKEN: a token for a professional (Business or Creator) account with
             instagram_business_content_publish. IG_USER_ID is needed only for Facebook-login
             tokens. IG_API_VERSION overrides the Graph API version.

Only the standard library is used for HTTP so the pipeline keeps its small dependency set.
"""

from __future__ import annotations

import json
import os
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

REPO_ROOT = Path(__file__).resolve().parents[2]
TOKEN_DIR = REPO_ROOT / ".cache" / "publish"

YT_SCOPE = "https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.readonly"
YT_AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
YT_TOKEN = "https://oauth2.googleapis.com/token"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_CHANNELS = "https://www.googleapis.com/youtube/v3/channels"
YT_TITLE_MAX = 100
YT_DESC_MAX = 5000
IG_CAPTION_MAX = 2200
IG_POLL_SEC = 5
IG_POLL_MAX = 120  # ~10 minutes


class PublishError(RuntimeError):
    pass


@dataclass
class Response:
    status: int
    headers: dict
    body: bytes

    def json(self) -> dict:
        return json.loads(self.body or b"{}")


def _http(method: str, url: str, *, params: Optional[dict] = None, data: Optional[bytes] = None,
          headers: Optional[dict] = None, timeout: int = 300) -> Response:
    if params:
        url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return Response(r.status, {k.lower(): v for k, v in r.headers.items()}, r.read())
    except urllib.error.HTTPError as e:
        body = e.read()
        raise PublishError(f"{method} {url.split('?')[0]} → HTTP {e.code}: {_err_text(body)}") from None


def _err_text(body: bytes) -> str:
    try:
        err = json.loads(body).get("error")
        if isinstance(err, dict):
            return err.get("message") or json.dumps(err)
        return str(err or body[:300])
    except Exception:
        return body[:300].decode(errors="replace")


def _form(d: dict) -> bytes:
    return urllib.parse.urlencode(d).encode()


# ---------------------------------------------------------------- YouTube


def yt_configured() -> bool:
    return bool(os.environ.get("YOUTUBE_CLIENT_ID") and os.environ.get("YOUTUBE_CLIENT_SECRET"))


def _yt_store() -> Path:
    return TOKEN_DIR / "youtube.json"


def yt_connected() -> Optional[dict]:
    f = _yt_store()
    return json.loads(f.read_text()) if f.exists() else None


def yt_auth_url(redirect_uri: str) -> tuple[str, str]:
    state = secrets.token_urlsafe(16)
    q = {
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": YT_SCOPE,
        "access_type": "offline",
        "prompt": "consent",
        "state": state,
    }
    return f"{YT_AUTH}?{urllib.parse.urlencode(q)}", state


def yt_finish_auth(code: str, redirect_uri: str, http: Callable = _http) -> dict:
    tok = http("POST", YT_TOKEN, data=_form({
        "code": code,
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "redirect_uri": redirect_uri,
        "grant_type": "authorization_code",
    }), headers={"content-type": "application/x-www-form-urlencoded"}).json()
    if "refresh_token" not in tok:
        raise PublishError("Google returned no refresh token; remove the app's access in your Google account and connect again")
    channel = None
    try:
        ch = http("GET", YT_CHANNELS, params={"part": "snippet", "mine": "true"},
                  headers={"authorization": f"Bearer {tok['access_token']}"}).json()
        channel = ch["items"][0]["snippet"]["title"] if ch.get("items") else None
    except Exception:
        pass
    saved = {"refresh_token": tok["refresh_token"], "channel": channel}
    TOKEN_DIR.mkdir(parents=True, exist_ok=True)
    _yt_store().write_text(json.dumps(saved))
    os.chmod(_yt_store(), 0o600)
    return saved


def yt_disconnect() -> None:
    _yt_store().unlink(missing_ok=True)


def _yt_access_token(http: Callable) -> str:
    saved = yt_connected()
    if not saved:
        raise PublishError("YouTube is not connected")
    tok = http("POST", YT_TOKEN, data=_form({
        "client_id": os.environ["YOUTUBE_CLIENT_ID"],
        "client_secret": os.environ["YOUTUBE_CLIENT_SECRET"],
        "refresh_token": saved["refresh_token"],
        "grant_type": "refresh_token",
    }), headers={"content-type": "application/x-www-form-urlencoded"}).json()
    return tok["access_token"]


def shorts_title(title: str) -> str:
    title = " ".join(title.split())
    if "#shorts" not in title.lower():
        room = YT_TITLE_MAX - len(" #Shorts")
        title = (title[: room - 1].rstrip() + "…" if len(title) > room else title) + " #Shorts"
    return title[:YT_TITLE_MAX]


def post_youtube(mp4: Path, title: str, description: str, privacy: str = "public",
                 http: Callable = _http) -> dict:
    """Resumable upload to the authorised channel. Returns {id, url}."""
    if privacy not in ("public", "unlisted", "private"):
        raise PublishError(f"Bad privacy setting: {privacy}")
    token = _yt_access_token(http)
    data = mp4.read_bytes()
    meta = {
        "snippet": {
            "title": shorts_title(title),
            "description": description[:YT_DESC_MAX],
            "categoryId": "27",  # Education
        },
        "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False},
    }
    start = http("POST", YT_UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"},
                  data=json.dumps(meta).encode(), headers={
                      "authorization": f"Bearer {token}",
                      "content-type": "application/json; charset=UTF-8",
                      "x-upload-content-type": "video/mp4",
                      "x-upload-content-length": str(len(data)),
                  })
    location = start.headers.get("location")
    if not location:
        raise PublishError("YouTube did not return an upload URL")
    done = http("PUT", location, data=data, headers={
        "authorization": f"Bearer {token}", "content-type": "video/mp4",
    }, timeout=900).json()
    vid = done.get("id")
    if not vid:
        raise PublishError(f"Upload finished without a video id: {done}")
    return {"id": vid, "url": f"https://youtube.com/shorts/{vid}",
            "privacy": done.get("status", {}).get("privacyStatus", privacy)}


# ---------------------------------------------------------------- Instagram


def ig_configured() -> bool:
    return bool(os.environ.get("IG_ACCESS_TOKEN"))


def _ig() -> tuple[str, str, str]:
    token = os.environ.get("IG_ACCESS_TOKEN", "")
    if not token:
        raise PublishError("Set IG_ACCESS_TOKEN to post to Instagram")
    # Instagram-login tokens start with "IG"; Facebook-login tokens use the Facebook Graph host.
    host = "https://graph.instagram.com" if token.startswith("IG") else "https://graph.facebook.com"
    return token, host, os.environ.get("IG_API_VERSION", "v24.0")


def ig_account(http: Callable = _http) -> dict:
    token, host, ver = _ig()
    uid = os.environ.get("IG_USER_ID")
    if uid:
        me = http("GET", f"{host}/{ver}/{uid}", params={"fields": "username", "access_token": token}).json()
        return {"user_id": uid, "username": me.get("username")}
    if "graph.facebook.com" in host:
        raise PublishError("Set IG_USER_ID (the Instagram professional account id) when using a Facebook-login token")
    me = http("GET", f"{host}/{ver}/me", params={"fields": "user_id,username", "access_token": token}).json()
    return {"user_id": me.get("user_id") or me.get("id"), "username": me.get("username")}


def post_instagram(mp4: Path, caption: str, http: Callable = _http,
                   sleep: Callable[[float], None] = time.sleep) -> dict:
    """Create a REELS container, upload the file to it, wait for processing, publish."""
    token, host, ver = _ig()
    uid = ig_account(http)["user_id"]
    data = mp4.read_bytes()
    c = http("POST", f"{host}/{ver}/{uid}/media", data=_form({
        "media_type": "REELS",
        "upload_type": "resumable",
        "caption": caption[:IG_CAPTION_MAX],
        "share_to_feed": "true",
        "access_token": token,
    }), headers={"content-type": "application/x-www-form-urlencoded"}).json()
    cid = c.get("id")
    if not cid:
        raise PublishError(f"Instagram did not create a media container: {c}")
    upload_url = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{ver}/{cid}"
    http("POST", upload_url, data=data, headers={
        "authorization": f"OAuth {token}",
        "offset": "0",
        "file_size": str(len(data)),
        "content-type": "application/octet-stream",
    }, timeout=900)
    for _ in range(IG_POLL_MAX):
        st = http("GET", f"{host}/{ver}/{cid}", params={"fields": "status_code,status", "access_token": token}).json()
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise PublishError(f"Instagram could not process the video: {st.get('status') or code}")
        sleep(IG_POLL_SEC)
    else:
        raise PublishError("Instagram is still processing the video; try publishing again later")
    pub = http("POST", f"{host}/{ver}/{uid}/media_publish", data=_form({
        "creation_id": cid, "access_token": token,
    }), headers={"content-type": "application/x-www-form-urlencoded"}).json()
    mid = pub.get("id")
    url = None
    try:
        url = http("GET", f"{host}/{ver}/{mid}", params={"fields": "permalink", "access_token": token}).json().get("permalink")
    except PublishError:
        pass
    return {"id": mid, "url": url}


# ---------------------------------------------------------------- captions


def default_copy(sb) -> dict:
    """Title and caption drafted from the storyboard; the Studio lets the user edit both."""
    headline = takeaway = ""
    for s in sb.scenes:
        if s.template == "title_hook" and not headline:
            headline = s.data.get("headline", "")
        if s.template == "takeaway_card":
            takeaway = s.data.get("takeaway", "")
    title = headline or sb.title or "Explained in 60 seconds"
    credit = f"Source: {sb.source.label}" + (f" ({sb.source.url})" if sb.source.url else "")
    body = "\n\n".join(x for x in [headline, takeaway, credit, "#systemdesign #softwareengineering #learntocode"] if x)
    return {"title": title, "caption": body}
