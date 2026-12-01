"""
پاک‌سازی HTML ویرایشگر (با nh3) — تنها HTML امنِ «قالب‌دار» ذخیره می‌شود:
 - بدون script، on*=، style، javascript: و iframeهای ناشناس؛
 - فقط کلاس‌های مجاز (چینش، عکس، جدول) تا قالب در سایت هیچ‌وقت به‌هم نریزد؛
 - عنوان h1 به h2 تبدیل می‌شود (h1 مخصوص عنوان نوشته است).
"""
from __future__ import annotations

import html
import re

import nh3

from .video import is_allowed_embed

TAGS = {
    "p", "br", "h2", "h3", "h4", "h5", "h6", "strong", "b", "em", "i", "u", "s", "sub", "sup", "mark", "small",
    "blockquote", "ul", "ol", "li", "a", "img", "figure", "figcaption", "hr", "pre", "code", "span", "div",
    "table", "caption", "colgroup", "col", "thead", "tbody", "tfoot", "tr", "th", "td",
    "video", "source", "iframe",
}

ATTRIBUTES = {
    "*": {"class", "dir"},
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "title", "width", "height", "loading", "data-media-id"},
    "video": {"src", "controls", "preload", "poster", "width", "height", "playsinline", "data-media-id"},
    "source": {"src", "type", "data-media-id"},
    "iframe": {"src", "title", "width", "height", "allowfullscreen", "loading"},
    "td": {"colspan", "rowspan", "scope"},
    "th": {"colspan", "rowspan", "scope"},
    "col": {"span"},
    "colgroup": {"span"},
    "ol": {"start", "type"},
}

URL_SCHEMES = {"http", "https", "mailto", "tel"}

CLASS_RE = re.compile(
    r"^(align-(left|center|right|justify)|image|img-(left|right|center|full)|lead|callout(-[a-z]+)?"
    r"|blog-[a-z0-9_-]+|table-[a-z0-9-]+)$"
)
_DIGITS = re.compile(r"^\d{1,12}$")
_SIZE = re.compile(r"^\d{1,4}%?$")
_LOADING = {"lazy", "eager"}
_PRELOAD = {"none", "metadata", "auto"}
_OL_TYPES = {"1", "a", "A", "i", "I"}


def _attr_filter(element: str, attribute: str, value: str):
    """مقدار هر attribute مجاز را اعتبارسنجی می‌کند؛ None = حذف."""
    value = value.strip()
    if attribute == "class":
        kept = [c for c in value.split() if CLASS_RE.match(c)]
        return " ".join(kept) or None
    if attribute == "dir":
        return value if value in ("rtl", "ltr") else None
    if attribute == "data-media-id":
        return value if _DIGITS.match(value) else None
    if attribute == "target":
        return "_blank" if value == "_blank" else None
    if attribute in ("width", "height"):
        return value if _SIZE.match(value) else None
    if attribute == "loading":
        return value if value in _LOADING else None
    if attribute == "preload":
        return value if value in _PRELOAD else None
    if attribute in ("colspan", "rowspan", "span", "start"):
        return value if _DIGITS.match(value) else None
    if attribute == "type" and element == "ol":
        return value if value in _OL_TYPES else None
    if attribute == "scope":
        return value if value in ("row", "col", "rowgroup", "colgroup") else None
    if attribute == "src" and element == "iframe":
        return value if is_allowed_embed(value) else None
    if attribute in ("src", "poster") and element in ("img", "video", "source"):
        # فقط آدرس نسبی/http(s)؛ data: و javascript: رد می‌شود (nh3 هم scheme را بررسی می‌کند)
        return value if not re.match(r"^\s*(data|javascript|vbscript):", value, re.I) else None
    if attribute == "type" and element == "source":
        return value if re.fullmatch(r"(video|audio)/[a-z0-9.+-]+", value) else None
    return value


_BLOCK_END = re.compile(r"</(p|div|li|h[1-6]|tr|figcaption|blockquote|pre|td|th|caption)>|<br\s*/?>|<hr\s*/?>", re.I)


def sanitize_html(raw: str) -> str:
    raw = (raw or "").strip()
    if not raw:
        return ""
    raw = re.sub(r"<(/?)h1\b", r"<\1h2", raw, flags=re.I)  # h1 فقط برای عنوان نوشته
    cleaned = nh3.clean(
        raw,
        tags=TAGS,
        attributes=ATTRIBUTES,
        url_schemes=URL_SCHEMES,
        link_rel="noopener noreferrer",
        strip_comments=True,
        attribute_filter=_attr_filter,
    )
    # iframe بدون src معتبر (که فیلتر کرد) بی‌فایده است
    cleaned = re.sub(r"<iframe(?![^>]*\bsrc=)[^>]*>\s*</iframe>", "", cleaned)
    return cleaned.strip()


def html_to_text(raw: str) -> str:
    """متن ساده (برای جستجو، خلاصه و شمارش کلمه)."""
    if not raw:
        return ""
    spaced = _BLOCK_END.sub(" ", raw)
    text = nh3.clean(spaced, tags=set(), attributes={})
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def count_words(text: str) -> int:
    return len(re.findall(r"[\w\u200c]+", text or "", flags=re.UNICODE))


_MEDIA_ID = re.compile(r'data-media-id="(\d{1,12})"')


def extract_media_ids(raw: str) -> set[int]:
    return {int(m) for m in _MEDIA_ID.findall(raw or "")}
