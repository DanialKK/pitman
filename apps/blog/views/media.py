from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import FormView, ListView, UpdateView

from apps.core.mixins import EditorRequiredMixin, SuccessMessageMixin
from apps.filestore.services import active_label

from .. import services
from ..forms import MediaEditForm, MediaUploadForm
from ..models import Media


class MediaListView(EditorRequiredMixin, ListView):
    template_name = "blog/media_list.html"
    context_object_name = "items"
    paginate_by = 24

    def get_queryset(self):
        qs = Media.objects.select_related("storage_config")
        kind = self.request.GET.get("kind")
        if kind in ("image", "video"):
            qs = qs.filter(kind=kind)
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(alt_text__icontains=q) | Q(original_name__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["kind"] = self.request.GET.get("kind", "")
        ctx["q"] = self.request.GET.get("q", "")
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class MediaUploadView(EditorRequiredMixin, FormView):
    template_name = "blog/media_upload.html"
    form_class = MediaUploadForm
    success_url = reverse_lazy("blog:media_list")

    def get_context_data(self, **kwargs):
        from django.conf import settings

        ctx = super().get_context_data(**kwargs)
        ctx.update(storage_label=active_label(), max_image_mb=settings.MEDIA_MAX_IMAGE_MB, max_video_mb=settings.MEDIA_MAX_VIDEO_MB)
        return ctx

    def form_valid(self, form):
        created, errors = [], []
        for f in form.cleaned_data["files"]:
            try:
                created.append(services.create_media(f, self.request.user))
            except ValidationError as exc:
                errors.append(f"{f.name}: " + " ".join(exc.messages))
            except Exception as exc:  # noqa: BLE001 — خطای S3/شبکه
                errors.append(f"{f.name}: ذخیره ناموفق بود ({type(exc).__name__}). تنظیمات سرور S3 را بررسی کنید.")
        for url in form.cleaned_data["link_list"]:
            try:
                created.append(services.create_media_from_url(url, self.request.user))
            except ValidationError as exc:
                errors.append(f"{url}: " + " ".join(exc.messages))
        for e in errors:
            messages.error(self.request, e)
        if created:
            messages.success(self.request, f"{len(created)} رسانه اضافه شد.")
        return redirect(self.get_success_url()) if created or not errors else self.form_invalid(form)


class MediaUpdateView(EditorRequiredMixin, SuccessMessageMixin, UpdateView):
    model = Media
    form_class = MediaEditForm
    template_name = "blog/media_form.html"
    success_url = reverse_lazy("blog:media_list")
    success_message = "رسانه ذخیره شد."

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["used_in"] = list(self.object.used_in()[:20])
        return ctx


class MediaDeleteView(EditorRequiredMixin, View):
    """حذف رسانه؛ اگر در نوشته‌ای استفاده شده باشد حذف نمی‌شود (تا نوشته‌ها خراب نشوند)."""

    def _media(self, pk):
        return get_object_or_404(Media, pk=pk)

    def get(self, request, pk):
        media = self._media(pk)
        return render(request, "blog/media_delete.html", {"media": media, "used_in": list(media.used_in()[:20])})

    def post(self, request, pk):
        media = self._media(pk)
        used = media.used_in()
        if used.exists():
            messages.error(request, f"این رسانه در {used.count()} نوشته استفاده شده و حذف نمی‌شود. اول از نوشته‌ها بردارید.")
            return redirect("blog:media_update", pk=media.pk)
        if media.used_in_settings():
            messages.error(request, "این رسانه در «تنظیمات مجموعه» (عکس هدر یا قوانین) استفاده شده و حذف نمی‌شود.")
            return redirect("blog:media_update", pk=media.pk)
        media.delete()
        messages.success(request, "رسانه حذف شد.")
        return redirect("blog:media_list")
