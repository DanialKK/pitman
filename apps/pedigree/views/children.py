"""
CRUD عمومی برای رکوردهای وابسته به سگ (سلامت، رسانه، عنوان، ...).
برای افزودن یک نوع جدید فقط یک ChildResource به RESOURCES اضافه کنید.
"""
from dataclasses import dataclass

from django.contrib import messages
from django.forms import Form
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.generic import CreateView, DeleteView, FormView, UpdateView

from apps.core.mixins import EditorRequiredMixin
from apps.filestore.services import active_label

from .. import forms
from ..models import (
    Dog, DogDisease, DogMedia, DogOwnership, DogRegistration, DogTitle, HealthRecord,
    MedicalEvent, TemperamentProfile, TemperamentTest, WeightLog,
)


@dataclass(frozen=True)
class ChildResource:
    slug: str
    model: type
    form_class: type
    label: str
    anchor: str  # بخش صفحهٔ سگ که بعد از ذخیره به آن برمی‌گردیم


_RESOURCES = [
    ChildResource("disease", DogDisease, forms.DiseaseForm, "بیماری", "health"),
    ChildResource("ownership", DogOwnership, forms.OwnershipForm, "سرپرست / فروش", "owner"),
    ChildResource("health", HealthRecord, forms.HealthRecordForm, "سابقهٔ سلامت", "health"),
    ChildResource("medical", MedicalEvent, forms.MedicalEventForm, "رویداد درمانی", "health"),
    ChildResource("weight", WeightLog, forms.WeightLogForm, "ثبت وزن", "health"),
    ChildResource("media", DogMedia, forms.MediaForm, "عکس / فیلم", "media"),
    ChildResource("registration", DogRegistration, forms.RegistrationForm, "ثبت رسمی", "records"),
    ChildResource("title", DogTitle, forms.TitleForm, "عنوان", "records"),
    ChildResource("temperament-test", TemperamentTest, forms.TemperamentTestForm, "تست اخلاق", "temperament"),
]
RESOURCES = {r.slug: r for r in _RESOURCES}


class ChildMixin(EditorRequiredMixin):
    template_name = "pedigree/child_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.resource = RESOURCES.get(kwargs["resource"])
        if not self.resource:
            raise Http404
        self.dog = get_object_or_404(Dog, pk=kwargs["dog_pk"])
        return super().dispatch(request, *args, **kwargs)

    @property
    def model(self):
        return self.resource.model

    def get_queryset(self):
        return self.resource.model.objects.filter(dog=self.dog)

    def get_form_class(self):
        return self.resource.form_class

    def get_success_url(self):
        return reverse("pedigree:dog_detail", args=[self.dog.pk]) + f"#{self.resource.anchor}"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(dog=self.dog, resource=self.resource)
        quick = {
            "disease": ("pedigree:lookup_create", ["diseases"], "+ بیماری جدید به فهرست"),
            "ownership": ("pedigree:person_create", [], "+ سرپرست جدید"),
        }.get(self.resource.slug)
        if quick:
            ctx["quick_add"] = {"url": reverse(quick[0], args=quick[1]), "label": quick[2]}
        return ctx


class ChildCreateView(ChildMixin, CreateView):
    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs["instance"] = self.resource.model(dog=self.dog)
        return kwargs

    def form_valid(self, form):
        messages.success(self.request, f"{self.resource.label} ثبت شد.")
        return super().form_valid(form)


class ChildUpdateView(ChildMixin, UpdateView):
    def form_valid(self, form):
        messages.success(self.request, "تغییرات ذخیره شد.")
        return super().form_valid(form)


class ChildDeleteView(ChildMixin, DeleteView):
    template_name = "pedigree/confirm_delete.html"

    def get_form_class(self):  # فرم خالی تأیید حذف (نه فرم مدل)
        return Form

    def form_valid(self, form):
        messages.success(self.request, "حذف شد.")
        return super().form_valid(form)


class MediaBulkCreateView(EditorRequiredMixin, FormView):
    """آپلود چند عکس/فیلم و ثبت لینک‌ها؛ فایل‌ها روی S3 فعال (یا سرور اصلی) ذخیره می‌شوند."""

    template_name = "pedigree/media_upload.html"
    form_class = forms.MediaBulkForm

    def dispatch(self, request, *args, **kwargs):
        self.dog = get_object_or_404(Dog, pk=kwargs["dog_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        from django.conf import settings

        ctx = super().get_context_data(**kwargs)
        ctx.update(
            dog=self.dog, storage_label=active_label(),
            max_image_mb=settings.MEDIA_MAX_IMAGE_MB, max_video_mb=settings.MEDIA_MAX_VIDEO_MB,
        )
        return ctx

    def form_valid(self, form):
        from django.core.exceptions import ValidationError

        from ..services.media import create_media_batch

        try:
            created = create_media_batch(
                self.dog,
                files=form.cleaned_data["files"],
                links=form.cleaned_data["link_list"],
                caption=form.cleaned_data["caption"],
                taken_on=form.cleaned_data["taken_on"],
            )
        except ValidationError as exc:
            for msg in exc.messages:
                form.add_error(None, msg)
            return self.form_invalid(form)
        except Exception as exc:  # noqa: BLE001 — خطای S3/شبکه به‌جای صفحهٔ ۵۰۰
            form.add_error(None, f"ذخیرهٔ فایل ناموفق بود ({type(exc).__name__}). تنظیمات سرور S3 را در /admin/ بررسی کنید.")
            return self.form_invalid(form)
        messages.success(self.request, f"{len(created)} مورد ثبت شد.")
        return redirect(reverse("pedigree:dog_detail", args=[self.dog.pk]) + "#media")


class TemperamentEditView(EditorRequiredMixin, UpdateView):
    template_name = "pedigree/temperament_form.html"
    form_class = forms.TemperamentProfileForm

    def dispatch(self, request, *args, **kwargs):
        self.dog = get_object_or_404(Dog, pk=kwargs["dog_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_object(self, queryset=None):
        obj, _ = TemperamentProfile.objects.get_or_create(dog=self.dog)
        return obj

    def get_success_url(self):
        return reverse("pedigree:dog_detail", args=[self.dog.pk]) + "#temperament"

    def form_valid(self, form):
        messages.success(self.request, "پروفایل اخلاق ذخیره شد.")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["dog"] = self.dog
        ctx["rating_fields"] = [ctx["form"][f] for f in TemperamentProfile.RATING_FIELDS]
        return ctx
