"""JSON endpointهای ویرایشگر: آپلود، مرور کتابخانه، تشخیص لینک فیلم، افزودن سریع دسته."""
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import JsonResponse
from django.views import View

from apps.core.mixins import EditorRequiredMixin

from .. import services
from ..models import Category, Media
from ..video import resolve_video


def media_json(m: Media) -> dict:
    return {
        "id": m.pk, "kind": m.kind, "url": m.display_url, "title": m.title, "alt": m.alt_text,
        "caption": m.caption, "name": m.original_name or m.title, "size": m.size_bytes,
    }


class MediaUploadApiView(EditorRequiredMixin, View):
    def post(self, request):
        f = request.FILES.get("file")
        if not f:
            return JsonResponse({"error": "فایلی ارسال نشد."}, status=400)
        try:
            media = services.create_media(f, request.user, alt_text=request.POST.get("alt", ""))
        except ValidationError as exc:
            return JsonResponse({"error": " ".join(exc.messages)}, status=400)
        except Exception as exc:  # noqa: BLE001 — خطای S3/شبکه
            return JsonResponse({"error": f"ذخیره ناموفق بود ({type(exc).__name__})."}, status=500)
        return JsonResponse(media_json(media), status=201)


class MediaBrowseApiView(EditorRequiredMixin, View):
    PAGE = 24

    def get(self, request):
        qs = Media.objects.select_related("storage_config")
        kind = request.GET.get("kind")
        if kind in ("image", "video"):
            qs = qs.filter(kind=kind)
        q = (request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(alt_text__icontains=q) | Q(original_name__icontains=q))
        page = max(int(request.GET.get("page", 1)) if request.GET.get("page", "1").isdigit() else 1, 1)
        total = qs.count()
        items = list(qs[(page - 1) * self.PAGE: page * self.PAGE])
        return JsonResponse({"items": [media_json(m) for m in items], "page": page, "has_next": page * self.PAGE < total, "total": total})


class EmbedResolveApiView(EditorRequiredMixin, View):
    def get(self, request):
        return JsonResponse(resolve_video(request.GET.get("url", "")))


class CategoryQuickAddApiView(EditorRequiredMixin, View):
    def post(self, request):
        name = (request.POST.get("name") or "").strip()
        if not name:
            return JsonResponse({"error": "نام دسته را بنویسید."}, status=400)
        existing = Category.objects.filter(name__iexact=name).first()
        if existing:
            return JsonResponse({"id": existing.pk, "name": existing.name, "existing": True})
        parent = Category.objects.filter(pk=request.POST.get("parent")).first() if (request.POST.get("parent") or "").isdigit() else None
        cat = Category(name=name[:120], parent=parent)
        try:
            cat.full_clean(exclude=["slug"])
        except ValidationError as exc:
            return JsonResponse({"error": " ".join(exc.messages)}, status=400)
        cat.save()
        return JsonResponse({"id": cat.pk, "name": cat.path_name}, status=201)
