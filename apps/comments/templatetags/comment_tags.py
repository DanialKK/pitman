from django import template

from apps.comments.forms import PublicCommentForm
from apps.comments.services import approved_for
from apps.comments.spam import make_token
from apps.comments.targets import kind_of_content_type
from django.contrib.contenttypes.models import ContentType

register = template.Library()


@register.inclusion_tag("comments/_block.html", takes_context=True)
def comments_block(context, target):
    """بخش نظرات یک سگ یا نوشته: فقط نظرهای تأییدشده + فرم ثبت (بدون ورود)."""
    kind = kind_of_content_type(ContentType.objects.get_for_model(target))
    form = PublicCommentForm(initial={"token": make_token()})
    return {
        "request": context.get("request"),
        "target": target,
        "kind": kind,
        "comments": approved_for(target),
        "form": form,
    }
