from django import template
from django.utils.html import format_html_join

from apps.site.seo import page_nodes, to_script

register = template.Library()


@register.simple_tag(takes_context=True)
def jsonld(context, kind):
    """{% jsonld "dog" %}: همهٔ اسکریپت‌های JSON-LD مناسب آن صفحه (از متغیرهای context)."""
    return format_html_join("\n", "{}", ((to_script(n),) for n in page_nodes(kind, context.flatten())))
