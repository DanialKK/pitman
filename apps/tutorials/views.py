from django.contrib import messages
from django.db.models import Q
from django.http import Http404
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin, RoleRequiredMixin
from apps.filestore.services import active_label

from .forms import TutorialForm
from .models import Tutorial


class VisibleMixin:
    """ویرایشگرها پیش‌نویس‌ها را هم می‌بینند؛ بقیه فقط منتشرشده‌ها را."""

    def visible_queryset(self):
        qs = Tutorial.objects.all()
        if not self.request.user.is_editor:
            qs = qs.filter(is_published=True)
        return qs


class TutorialListView(VisibleMixin, RoleRequiredMixin, ListView):
    template_name = "tutorials/list.html"
    context_object_name = "tutorials"
    paginate_by = 12

    def get_queryset(self):
        qs = self.visible_queryset()
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = self.request.GET.get("q", "")
        ctx["querystring"] = f"q={ctx['q']}" if ctx["q"] else ""
        return ctx


class TutorialDetailView(VisibleMixin, RoleRequiredMixin, DetailView):
    template_name = "tutorials/detail.html"
    context_object_name = "tutorial"

    def get_queryset(self):
        return self.visible_queryset().select_related("storage_config", "author")


class TutorialFormMixin:
    model = Tutorial
    form_class = TutorialForm
    template_name = "tutorials/form.html"

    def get_context_data(self, **kwargs):
        from django.conf import settings

        ctx = super().get_context_data(**kwargs)
        ctx.update(storage_label=active_label(), max_video_mb=settings.MEDIA_MAX_VIDEO_MB)
        return ctx


class TutorialCreateView(EditorRequiredMixin, TutorialFormMixin, CreateView):
    def form_valid(self, form):
        form.instance.author = self.request.user
        try:
            response = super().form_valid(form)
        except Exception as exc:  # noqa: BLE001 — خطای S3/شبکه به‌جای صفحهٔ ۵۰۰
            form.add_error(None, f"ذخیرهٔ فیلم ناموفق بود ({type(exc).__name__}). تنظیمات سرور S3 را در /admin/ بررسی کنید.")
            return self.form_invalid(form)
        messages.success(self.request, "مطلب ثبت شد.")
        return response


class TutorialUpdateView(EditorRequiredMixin, TutorialFormMixin, UpdateView):
    def get_queryset(self):
        return Tutorial.objects.select_related("storage_config")

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
        except Exception as exc:  # noqa: BLE001
            form.add_error(None, f"ذخیرهٔ فیلم ناموفق بود ({type(exc).__name__}). تنظیمات سرور S3 را در /admin/ بررسی کنید.")
            return self.form_invalid(form)
        messages.success(self.request, "تغییرات ذخیره شد.")
        return response


class TutorialDeleteView(AdminRequiredMixin, DeleteView):
    model = Tutorial
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("tutorials:list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("tutorials:detail", args=[self.object.pk])
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "مطلب حذف شد.")
        return response
