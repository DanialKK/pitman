"""
سگ‌ها و نوشته‌ها تنها موجودیت‌هایی هستند که نظر می‌گیرند. افزودن موجودیت جدید = یک خط در KINDS.
"""
from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.http import Http404
from django.shortcuts import get_object_or_404

KINDS = {
    "dog": ("pedigree.Dog", "سگ"),
    "post": ("blog.Post", "نوشته"),
}


def model_for(kind):
    if kind not in KINDS:
        raise Http404
    return apps.get_model(KINDS[kind][0])


def get_target(kind, pk):
    return get_object_or_404(model_for(kind), pk=pk)


def content_type_for(kind):
    return ContentType.objects.get_for_model(model_for(kind))


def kind_of_content_type(ct: ContentType):
    for kind, (path, _) in KINDS.items():
        app_label, model = path.split(".")
        if ct.app_label == app_label and ct.model == model.lower():
            return kind
    return None


def kind_label(kind):
    return KINDS[kind][1]
