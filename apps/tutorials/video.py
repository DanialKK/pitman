"""تشخیص نوع لینک فیلم: embed (یوتیوب، ویمئو، آپارات)، فایل مستقیم، یا لینک ساده."""
from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

DIRECT_EXT = (".mp4", ".webm", ".mov", ".m4v")
_YT_ID = re.compile(r"^[A-Za-z0-9_-]{6,20}$")


def _host(url: str) -> str:
    host = (urlparse(url).hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def resolve_video(url: str) -> dict:
    """
    برمی‌گرداند: {"kind": "iframe" | "video" | "link" | "none", "src": ...}
    فقط دامنه‌های شناخته‌شده embed می‌شوند؛ بقیه لینک ساده یا (برای mp4/webm) پخش‌کنندهٔ مستقیم.
    """
    if not url:
        return {"kind": "none", "src": ""}
    parsed = urlparse(url)
    host, parts = _host(url), [p for p in parsed.path.split("/") if p]

    vid = None
    if host in ("youtube.com", "m.youtube.com", "youtube-nocookie.com"):
        if parts[:1] == ["watch"]:
            vid = (parse_qs(parsed.query).get("v") or [None])[0]
        elif parts[:1] in (["embed"], ["shorts"], ["live"]) and len(parts) > 1:
            vid = parts[1]
    elif host == "youtu.be" and parts:
        vid = parts[0]
    if vid and _YT_ID.match(vid):
        return {"kind": "iframe", "src": f"https://www.youtube-nocookie.com/embed/{vid}"}

    if host in ("vimeo.com", "player.vimeo.com") and parts and parts[-1].isdigit():
        return {"kind": "iframe", "src": f"https://player.vimeo.com/video/{parts[-1]}"}

    if host == "aparat.com" and len(parts) >= 2 and parts[0] == "v" and re.match(r"^[A-Za-z0-9]+$", parts[1]):
        return {"kind": "iframe", "src": f"https://www.aparat.com/video/video/embed/videohash/{parts[1]}/vt/frame"}

    if parsed.path.lower().endswith(DIRECT_EXT):
        return {"kind": "video", "src": url}
    return {"kind": "link", "src": url}
