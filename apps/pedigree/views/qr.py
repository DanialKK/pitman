from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404
from django.views import View
from django.views.generic import TemplateView

from apps.core.mixins import RoleRequiredMixin
from apps.core.models import KennelSettings

from ..models import Dog
from ..services import qr

FORMATS = {
    "png": ("image/png", lambda url, label: qr.render_png(url, label)),
    "svg": ("image/svg+xml", lambda url, label: qr.render_svg(url, label).encode()),
}


class DogQRView(RoleRequiredMixin, TemplateView):
    """صفحهٔ QR هر سگ: پیش‌نمایش، دانلود PNG/SVG و چاپ."""

    template_name = "pedigree/dog_qr.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        dog = get_object_or_404(Dog, pk=self.kwargs["pk"])
        kennel = KennelSettings.load()
        url = qr.dog_qr_url(dog, self.request)
        layout = qr.plan_layout(qr.make_symbol(url), kennel.qr_label)
        ctx.update(
            dog=dog, url=url, layout=layout, kennel=kennel,
            label=layout.label, label_dropped=layout.dropped,
            configured_base=bool(settings.PUBLIC_BASE_URL),
        )
        return ctx


class DogQRImageView(RoleRequiredMixin, View):
    """تصویر QR؛ با ?download=1 به‌صورت فایل دانلودی."""

    def get(self, request, pk, fmt):
        if fmt not in FORMATS:
            raise Http404
        dog = get_object_or_404(Dog, pk=pk)
        content_type, render = FORMATS[fmt]
        data = render(qr.dog_qr_url(dog, request), KennelSettings.load().qr_label)
        response = HttpResponse(data, content_type=content_type)
        if request.GET.get("download"):
            response["Content-Disposition"] = f'attachment; filename="{dog.code}-qr.{fmt}"'
        response["Cache-Control"] = "private, no-cache"
        return response
