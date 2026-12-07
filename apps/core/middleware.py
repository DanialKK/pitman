"""Middleware shared by the whole project."""
import re

_LATIN_TO_PERSIAN = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

# One token per tag, comment, doctype or text run.
_TOKEN_RE = re.compile(
    r"""<!--.*?-->|<![^>]*>|<(/?)([a-zA-Z][a-zA-Z0-9:-]*)((?:"[^"]*"|'[^']*'|[^'">])*)>|[^<]+|<""",
    re.DOTALL,
)
_ENTITY_RE = re.compile(r"(&#?\w+;)")
_KEEP_ATTR_RE = re.compile(r"\sdata-keep-latin(?=[\s=/>]|$)", re.IGNORECASE)
_RAW_TAGS = {"script", "style", "textarea", "pre", "code"}
_VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr",
}


def _convert_text(text: str) -> str:
    """Convert digits in a text run, leaving HTML entities such as ``&#123;`` alone."""
    parts = _ENTITY_RE.split(text)
    for i in range(0, len(parts), 2):
        parts[i] = parts[i].translate(_LATIN_TO_PERSIAN)
    return "".join(parts)


def persianize_html(html: str) -> str:
    """Return ``html`` with 0-9 turned into ۰-۹ in text nodes only."""
    out = []
    raw = None  # name of the raw-text element we are inside (script, style, ...)
    keep = None  # [tag, depth] while inside a data-keep-latin element
    for m in _TOKEN_RE.finditer(html):
        token = m.group(0)
        name = m.group(2)
        if name is None:  # text, comment, doctype or a stray "<"
            if raw is None and keep is None and not token.startswith("<"):
                token = _convert_text(token)
            out.append(token)
            continue
        closing, name = bool(m.group(1)), name.lower()
        if raw is not None:
            if closing and name == raw:
                raw = None
        elif keep is not None:
            if name == keep[0] and name not in _VOID_TAGS:
                keep[1] += -1 if closing else (0 if token.endswith("/>") else 1)
                if keep[1] <= 0:
                    keep = None
        elif not closing and not token.endswith("/>"):
            if name in _RAW_TAGS:
                raw = name
            elif name not in _VOID_TAGS and _KEEP_ATTR_RE.search(" " + m.group(3)):
                keep = [name, 1]
        out.append(token)
    return "".join(out)


class PersianDigitsMiddleware:
    """Show Persian digits on public-site HTML (full pages and HTMX fragments)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        match = getattr(request, "resolver_match", None)
        if (
            match is None
            or match.namespace != "site"
            or response.streaming
            or response.status_code not in (200, 404)
            or not response.get("Content-Type", "").startswith("text/html")
            or response.get("Content-Encoding")
        ):
            return response
        response.content = persianize_html(response.content.decode(response.charset))
        if response.has_header("Content-Length"):
            response["Content-Length"] = str(len(response.content))
        return response
