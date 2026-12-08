"""One upload rule for every image field (blog, pedigree, core).

- IMAGE_EXT is the single list of allowed image extensions (SVG included).
- RASTER_IMAGE_EXT is the same list without SVG, for places that need a real raster image.
- SVG is only ever shown through <img> or CSS background-image, never inline, and it is
  rejected when it could run code or load anything from outside (see validate_svg).
"""
import re
import xml.etree.ElementTree as ET

from django.conf import settings
from django.core.exceptions import ValidationError

IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".avif", ".svg")
RASTER_IMAGE_EXT = tuple(e for e in IMAGE_EXT if e != ".svg")
SVG_MIME = "image/svg+xml"
SVG_MAX_BYTES = 1024 * 1024

_FORBIDDEN_TAGS = {"script", "foreignobject", "iframe", "object", "embed", "handler", "listener"}
_RAW_BAD = re.compile(rb"<!entity|<!doctype[^>]*\[|<\?xml-stylesheet", re.I)
_EXTERNAL_URL = re.compile(r"url\(\s*['\"]?\s*(?:https?:|//)", re.I)
_SAFE_DATA = re.compile(r"^data:image/(?:png|jpe?g|gif|webp);base64,", re.I)


def looks_like_svg(head: bytes) -> bool:
    head = head.lstrip(b"\xef\xbb\xbf \t\r\n")
    return head[:4].lower() == b"<svg" or head[:5] == b"<?xml"


def _local(name: str) -> str:
    return name.rsplit("}", 1)[-1].lower()


def _squash(value: str) -> str:
    return re.sub(r"[\s\x00-\x20]+", "", value or "").lower()


def validate_svg(data: bytes) -> None:
    """Raises ValidationError (Persian) unless the SVG is plain graphics: no script, no event handlers,
    no javascript: URLs, no foreignObject, no external references, no XML entities."""
    if len(data) > SVG_MAX_BYTES:
        raise ValidationError("حجم فایل SVG بیشتر از ۱ مگابایت است.")
    if _RAW_BAD.search(data):
        raise ValidationError("فایل SVG شامل تعریف موجودیت (ENTITY/DOCTYPE) یا شیوه‌نامهٔ بیرونی است و پذیرفته نمی‌شود.")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError):
        raise ValidationError("فایل SVG معتبر نیست.")
    if _local(root.tag) != "svg":
        raise ValidationError("فایل SVG معتبر نیست (عنصر اصلی svg نیست).")
    for el in root.iter():
        tag = _local(el.tag) if isinstance(el.tag, str) else ""
        if tag in _FORBIDDEN_TAGS:
            raise ValidationError(f"فایل SVG شامل عنصر ناامن «{tag}» است و پذیرفته نمی‌شود.")
        texts = [el.text or ""] if tag == "style" else []
        for key, value in el.attrib.items():
            attr = _local(key)
            if attr.startswith("on"):
                raise ValidationError("فایل SVG شامل رویداد اسکریپتی (on…) است و پذیرفته نمی‌شود.")
            if attr in ("href", "src"):
                v = (value or "").strip()
                if not (v.startswith("#") or _SAFE_DATA.match(v)):
                    raise ValidationError("فایل SVG به منبع بیرونی ارجاع می‌دهد و پذیرفته نمی‌شود.")
            if tag in ("set", "animate", "animatetransform", "animatemotion") and attr == "attributename":
                if _local(value).endswith("href") or _local(value).startswith("on"):
                    raise ValidationError("فایل SVG شامل انیمیشن ناامن است و پذیرفته نمی‌شود.")
            texts.append(value or "")
        for t in texts:
            squashed = _squash(t)
            if "javascript:" in squashed or "vbscript:" in squashed or "data:text/html" in squashed:
                raise ValidationError("فایل SVG شامل آدرس javascript: است و پذیرفته نمی‌شود.")
            if _EXTERNAL_URL.search(t) or "@import" in t.lower():
                raise ValidationError("فایل SVG به منبع بیرونی ارجاع می‌دهد و پذیرفته نمی‌شود.")


def read_all(f) -> bytes:
    pos = f.tell() if hasattr(f, "tell") else 0
    f.seek(0)
    data = f.read()
    f.seek(pos or 0)
    return data


def check_image_upload(f, *, allowed_ext=IMAGE_EXT) -> str:
    """Extension, size and (for SVG) content check of one uploaded image. Returns the extension.
    Raises ValidationError with a Persian message."""
    import os

    ext = os.path.splitext(f.name)[1].lower()
    if ext not in allowed_ext:
        raise ValidationError(f"پسوند عکس مجاز نیست. مجاز: {' '.join(allowed_ext)}")
    limit = settings.MEDIA_MAX_IMAGE_MB
    if f.size > limit * 1024 * 1024:
        raise ValidationError(f"حجم عکس بیشتر از {limit} مگابایت است.")
    if ext == ".svg":
        validate_svg(read_all(f))
    return ext
