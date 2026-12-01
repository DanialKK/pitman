"""
تبدیل HTML ذخیره‌شده به HTML نمایشی برای سایت/پیش‌نمایش:
 - آدرس عکس و فیلم‌های کتابخانه (data-media-id) از backend فعلی ساخته می‌شود؛ پس با تغییر S3،
   دامنه یا لینک امضاشده، نوشته‌های قدیمی هرگز خراب نمی‌شوند.
 - جدول‌ها داخل wrapper قابل اسکرول می‌روند تا چیدمان صفحه به‌هم نریزد.
"""
from __future__ import annotations

import re
from html import escape

_TAG_WITH_MEDIA = re.compile(r"<(?:img|video|source)\b[^<>]*\bdata-media-id=\"\d+\"[^<>]*>", re.I)
_MEDIA_ID = re.compile(r'data-media-id="(\d+)"')
_SRC = re.compile(r'\bsrc="[^"]*"')


def _with_src(tag: str, url: str) -> str:
    new_src = f'src="{escape(url, quote=True)}"'
    if _SRC.search(tag):
        return _SRC.sub(lambda _m: new_src, tag, count=1)
    return re.sub(r"\s*/?>$", lambda m: f" {new_src}{m.group(0).lstrip()}", tag, count=1)


def render_html(content: str) -> str:
    from .models import Media

    if not content:
        return ""
    ids = {int(i) for i in _MEDIA_ID.findall(content)}
    if ids:
        media = {m.pk: m for m in Media.objects.select_related("storage_config").filter(pk__in=ids)}

        def replace(match: re.Match) -> str:
            tag = match.group(0)
            m = media.get(int(_MEDIA_ID.search(tag).group(1)))
            return _with_src(tag, m.display_url) if m and m.display_url else tag

        content = _TAG_WITH_MEDIA.sub(replace, content)

    content = re.sub(r"<table\b", '<div class="blog-table-wrap"><table', content, flags=re.I)
    content = re.sub(r"</table>", "</table></div>", content, flags=re.I)
    return content
