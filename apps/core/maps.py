"""آدرس فریم (embed) نقشهٔ گوگل: از آدرس خالی یا از کد کامل <iframe ...> بیرون کشیده و فقط در صورت امن بودن پذیرفته می‌شود."""
import html
import re
from urllib.parse import parse_qs, urlparse

_SRC_RE = re.compile(r"""\bsrc\s*=\s*(["'])(.*?)\1""", re.I | re.S)
_HOSTS = {"www.google.com", "google.com", "maps.google.com"}


def extract_map_embed_url(value: str) -> str:
    """آدرس قابل‌نمایش در iframe را برمی‌گرداند؛ اگر نامعتبر بود رشتهٔ خالی.

    می‌پذیرد: خودِ آدرس (https://www.google.com/maps/embed?pb=...) یا کد کامل <iframe>.
    فقط https و دامنهٔ گوگل با مسیر /maps/embed (یا /maps?...output=embed). لینک‌های معمولی «اشتراک‌گذاری»
    (مثل maps.app.goo.gl یا /maps/place/...) در iframe باز نمی‌شوند و رد می‌شوند.
    """
    raw = (value or "").strip()
    if not raw:
        return ""
    if "<" in raw:
        m = _SRC_RE.search(raw)
        if not m:
            return ""
        raw = m.group(2)
    url = html.unescape(raw).strip()
    if re.search(r"\s", url):
        return ""
    try:
        p = urlparse(url)
        port = p.port
    except ValueError:
        return ""
    if p.scheme != "https" or p.hostname not in _HOSTS or p.username or port:
        return ""
    if p.path.startswith("/maps/embed"):
        return url
    if p.path == "/maps" and "embed" in parse_qs(p.query).get("output", []):
        return url
    return ""
