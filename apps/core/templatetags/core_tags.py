import datetime
import html
import re

import jdatetime
from django import template
from django.conf import settings
from django.utils import timezone
from django.utils.html import escape, strip_tags
from django.utils.safestring import mark_safe
from django.utils.text import Truncator

register = template.Library()


@register.filter
def jalali(value, fmt="%Y/%m/%d"):
    """
    تاریخ میلادی -> شمسی. {{ dog.birth_date|jalali }}
    datetime aware ابتدا به منطقهٔ زمانی پروژه برده می‌شود. با فرمت "long" نام ماه فارسی می‌آید
    (۱ فروردین ۱۴۰۵؛ ارقام لاتین؛ میان‌افزار ارقام را فارسی می‌کند).
    """
    if not value:
        return "—"
    if isinstance(value, datetime.datetime):
        if timezone.is_aware(value):
            value = timezone.localtime(value)
        value = value.date()
    if fmt == "long":
        return jdatetime.date.fromgregorian(date=value, locale="fa_IR").strftime("%d %B %Y").lstrip("0")
    return jdatetime.date.fromgregorian(date=value).strftime(fmt)


@register.filter
def commas(value):
    """۱۲۰۰ -> 1,200. ارقام در خروجی صفحه‌های عمومی با PersianDigitsMiddleware فارسی می‌شوند؛ شمارش‌گر جاوااسکریپت هم همین قالب را دارد."""
    try:
        return f"{int(value):,}"
    except (TypeError, ValueError):
        return value


@register.filter
def getattribute(obj, name):
    return getattr(obj, name, "")


@register.simple_tag(takes_context=True)
def abs_url(context, path=None, page=False):
    """
    آدرس مطلق برای canonical / og:url / og:image.
    پایه: settings.PUBLIC_BASE_URL، وگرنه دامنهٔ همین درخواست. فقط مسیر نگه داشته می‌شود (بدون ?q و ...)؛
    با page=True در صفحهٔ شمارهٔ N>1 فقط ?page=N اضافه می‌شود.
    {% abs_url %} = آدرس همین صفحه، {% abs_url some_path %} = آدرس مطلق همان مسیر/لینک.
    """
    request = context.get("request")
    path = (path or "").strip() or (request.path if request else "/")
    if path.startswith(("http://", "https://")):
        return path
    if not path.startswith("/"):
        path = "/" + path
    path = path.split("?", 1)[0].split("#", 1)[0]
    if page:
        page_obj = context.get("page_obj")
        number = getattr(page_obj, "number", 1)
        if number and number > 1:
            path = f"{path}?page={number}"
    base = settings.PUBLIC_BASE_URL
    if base:
        return base + path
    return request.build_absolute_uri(path) if request else path


class _CaptureNode(template.Node):
    def __init__(self, nodelist, var):
        self.nodelist, self.var = nodelist, var

    def render(self, context):
        context[self.var] = mark_safe(self.nodelist.render(context).strip())
        return ""


@register.tag
def capture(parser, token):
    """{% capture as x %}...{% endcapture %}: خروجی بلوک را در متغیر می‌گذارد (برای استفاده در چند متا)."""
    bits = token.split_contents()
    if len(bits) != 3 or bits[1] != "as":
        raise template.TemplateSyntaxError("استفاده: {% capture as نام %}")
    nodelist = parser.parse(("endcapture",))
    parser.delete_first_token()
    return _CaptureNode(nodelist, bits[2])


@register.filter
def seo_text(value, length=160):
    """متن را بدون تگ، با فاصلهٔ یکدست و کوتاه‌شده (~160 نویسه) برای meta description برمی‌گرداند."""
    text = strip_tags(html.unescape(str(value or "")))
    text = re.sub(r"\s+", " ", text).strip()
    return mark_safe(escape(Truncator(text).chars(int(length))))


@register.simple_tag
def icon(name, classes="h-5 w-5"):
    """آیکون‌های SVG ساده (stroke). برای افزودن آیکون جدید به ICONS اضافه کنید."""
    path = ICONS.get(name, ICONS["dot"])
    return mark_safe(
        f'<svg class="{classes}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
        f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{path}</svg>'
    )


ICONS = {
    "dot": '<circle cx="12" cy="12" r="3"/>',
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/>',
    "paw": '<circle cx="6" cy="10" r="2"/><circle cx="10" cy="5.5" r="2"/><circle cx="14" cy="5.5" r="2"/><circle cx="18" cy="10" r="2"/><path d="M12 12c-3 0-5.5 3-5.5 5.5 0 1.7 1.3 2.5 3 2.5 1 0 1.6-.4 2.5-.4s1.5.4 2.5.4c1.7 0 3-.8 3-2.5C17.5 15 15 12 12 12z"/>',
    "tree": '<circle cx="12" cy="5" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="19" cy="19" r="2"/><path d="M12 7v5M12 12H5v5M12 12h7v5"/>',
    "litter": '<circle cx="8" cy="9" r="3"/><circle cx="16" cy="9" r="3"/><path d="M3 20c0-3 2.2-5 5-5s5 2 5 5M11 20c0-3 2.2-5 5-5s5 2 5 5"/>',
    "list": '<path d="M8 6h13M8 12h13M8 18h13"/><circle cx="3.5" cy="6" r="1"/><circle cx="3.5" cy="12" r="1"/><circle cx="3.5" cy="18" r="1"/>',
    "chart": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "cog": '<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 00-.1-1.2l2-1.6-2-3.4-2.4 1a7 7 0 00-2-1.2L14 3h-4l-.5 2.6a7 7 0 00-2 1.2l-2.4-1-2 3.4 2 1.6A7 7 0 005 12c0 .4 0 .8.1 1.2l-2 1.6 2 3.4 2.4-1a7 7 0 002 1.2L10 21h4l.5-2.6a7 7 0 002-1.2l2.4 1 2-3.4-2-1.6c.1-.4.1-.8.1-1.2z"/>',
    "calendar": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.5"/><path d="M21 16l-5-5-8 8"/>',
    "video": '<rect x="3" y="5" width="14" height="14" rx="2"/><path d="M17 10l4-2v8l-4-2"/>',
    "heart": '<path d="M12 20s-7-4.4-7-10a4 4 0 017-2.6A4 4 0 0119 10c0 5.6-7 10-7 10z"/>',
    "user": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-7 8-7s8 3 8 7"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    # Heroicons (outline، MIT)
    "phone": '<path d="M2.25 6.75c0 8.284 6.716 15 15 15h2.25a2.25 2.25 0 0 0 2.25-2.25v-1.372c0-.516-.351-.966-.852-1.091l-4.423-1.106c-.44-.11-.902.055-1.173.417l-.97 1.293c-.282.376-.769.542-1.21.38a12.035 12.035 0 0 1-7.143-7.143c-.162-.441.004-.928.38-1.21l1.293-.97c.363-.271.527-.734.417-1.173L6.963 3.102a1.125 1.125 0 0 0-1.091-.852H4.5A2.25 2.25 0 0 0 2.25 4.5v2.25Z"/>',
    "shield-check": '<path d="M9 12.75 11.25 15 15 9.75m-3-7.036A11.959 11.959 0 0 1 3.598 6 11.99 11.99 0 0 0 3 9.749c0 5.592 3.824 10.29 9 11.623 5.176-1.332 9-6.03 9-11.622 0-1.31-.21-2.571-.598-3.751h-.152c-3.196 0-6.1-1.248-8.25-3.285Z"/>',
    "newspaper": '<path d="M12 7.5h1.5m-1.5 3h1.5m-7.5 3h7.5m-7.5 3h7.5m3-9h3.375c.621 0 1.125.504 1.125 1.125V18a2.25 2.25 0 0 1-2.25 2.25M16.5 7.5V18a2.25 2.25 0 0 0 2.25 2.25M16.5 7.5V4.875c0-.621-.504-1.125-1.125-1.125H4.125C3.504 3.75 3 4.254 3 4.875V18a2.25 2.25 0 0 0 2.25 2.25h13.5M6 7.5h3v3H6v-3Z"/>',
    "document-text": '<path d="M19.5 14.25v-2.625a3.375 3.375 0 0 0-3.375-3.375h-1.5A1.125 1.125 0 0 1 13.5 7.125v-1.5a3.375 3.375 0 0 0-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 0 0-9-9Z"/>',
    "arrow-left": '<path d="M10.5 19.5 3 12m0 0 7.5-7.5M3 12h18"/>',
    "tag": '<path d="M3 12V4h8l10 10-8 8L3 12z"/><circle cx="7.5" cy="8.5" r="1.2"/>',
    "chat": '<path d="M4 5h16v11H8l-4 4V5z"/>',
    "pen": '<path d="M4 20h4L19 9l-4-4L4 16v4z"/><path d="M13.5 6.5l4 4"/>',
    "out": '<path d="M9 21H5V3h4M16 17l5-5-5-5M21 12H9"/>',
}
