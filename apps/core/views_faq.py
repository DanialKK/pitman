"""
مدیریت «سوال و جواب» به‌صورت عمومی برای سه مالک مستقل:
  home     — صفحهٔ اصلی (تنظیمات مجموعه)
  variety  — زیررده‌های نژاد
  post     — نوشته‌های وبلاغ
هر مالک لیست و فرم جدا دارد و هیچ‌کدام با دیگری قاطی نمی‌شود.
"""
from django import forms
from django.contrib import messages
from django.forms import modelform_factory
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views import View

from apps.core.forms import StyledModelForm
from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin


def _spec(kind):
    from apps.blog.models import Post, PostFAQ
    from apps.core.models import HomeFAQ
    from apps.pedigree.models import Variety, VarietyFAQ

    specs = {
        "home": (HomeFAQ, None, None),
        "variety": (VarietyFAQ, Variety, "variety"),
        "post": (PostFAQ, Post, "post"),
    }
    if kind not in specs:
        raise Http404
    return specs[kind]


def _form_class(model):
    return modelform_factory(
        model, form=StyledModelForm, fields=["question", "answer", "sort_order", "is_active"],
        widgets={
            "question": forms.TextInput(attrs={"maxlength": 300}),
            "answer": forms.Textarea(attrs={"rows": 5, "maxlength": 3000}),
        },
    )


def _manage_url(kind, parent_pk):
    return reverse("core:faq_manage", args=[kind, parent_pk or 0])


def _parent_info(kind, parent):
    if kind == "home":
        return "صفحهٔ اصلی سایت", reverse("core:settings")
    if kind == "variety":
        return (f"زیررده «{parent.name}» ({parent.breed.name})",
                reverse("pedigree:lookup_list", args=["varieties"]) + f"?breed={parent.breed_id}")
    return f"نوشتهٔ «{parent.title}»", reverse("blog:post_update", args=[parent.pk])


class FAQManageView(EditorRequiredMixin, View):
    def _setup(self, kind, parent_pk):
        self.kind = kind
        self.model, parent_model, self.fk = _spec(kind)
        self.parent = get_object_or_404(parent_model, pk=parent_pk) if parent_model else None
        self.form_class = _form_class(self.model)

    def _items(self):
        qs = self.model.objects.all()
        return qs.filter(**{self.fk: self.parent}) if self.fk else qs

    def _render(self, request, form):
        label, back = _parent_info(self.kind, self.parent) if self.parent else ("صفحهٔ اصلی سایت", reverse("core:settings"))
        return render(request, "core/faq_manage.html", {
            "kind": self.kind, "parent": self.parent, "parent_label": label, "back_url": back,
            "items": self._items(), "form": form, "parent_pk": self.parent.pk if self.parent else 0,
        })

    def get(self, request, kind, parent_pk):
        self._setup(kind, parent_pk)
        return self._render(request, self.form_class())

    def post(self, request, kind, parent_pk):
        self._setup(kind, parent_pk)
        form = self.form_class(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            if self.fk:
                setattr(obj, self.fk, self.parent)
            obj.save()
            messages.success(request, "سؤال اضافه شد.")
            return redirect(_manage_url(kind, parent_pk))
        return self._render(request, form)


class FAQEditView(EditorRequiredMixin, View):
    def _setup(self, kind, pk):
        self.kind = kind
        self.model, _, self.fk = _spec(kind)
        self.item = get_object_or_404(self.model, pk=pk)
        self.form_class = _form_class(self.model)

    def _parent_pk(self):
        return getattr(self.item, f"{self.fk}_id", 0) if self.fk else 0

    def get(self, request, kind, pk):
        self._setup(kind, pk)
        return self._render(request, self.form_class(instance=self.item))

    def post(self, request, kind, pk):
        self._setup(kind, pk)
        form = self.form_class(request.POST, instance=self.item)
        if form.is_valid():
            form.save()
            messages.success(request, "سؤال ذخیره شد.")
            return redirect(_manage_url(kind, self._parent_pk()))
        return self._render(request, form)

    def _render(self, request, form):
        parent = getattr(self.item, self.fk) if self.fk else None
        label, back = _parent_info(self.kind, parent) if parent else ("صفحهٔ اصلی سایت", reverse("core:settings"))
        return render(request, "core/faq_form.html", {
            "form": form, "item": self.item, "parent_label": label,
            "back_url": _manage_url(self.kind, self._parent_pk()),
        })


class FAQDeleteView(AdminRequiredMixin, View):
    """فقط POST. حذف سؤال برگشت‌پذیر نیست؛ فقط مدیر."""

    def post(self, request, kind, pk):
        model, _, fk = _spec(kind)
        item = get_object_or_404(model, pk=pk)
        parent_pk = getattr(item, f"{fk}_id", 0) if fk else 0
        item.delete()
        messages.success(request, "سؤال حذف شد.")
        return redirect(_manage_url(kind, parent_pk))
