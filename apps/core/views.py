from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from apps.filestore.services import active_label

from .dashboard import collect_widgets, get_quick_actions, group_widgets
from .forms import StyledModelForm
from .mixins import AdminRequiredMixin, SuccessMessageMixin
from .models import HomeCard, HomeCounter, KennelSettings


class HomeView(TemplateView):
    """صفحهٔ اصلی عمومی (بدون نیاز به ورود): معرفی، شمارنده‌ها، کارت‌ها و دربارهٔ ما."""

    template_name = "core/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            kennel=KennelSettings.load(),
            counters=HomeCounter.objects.filter(is_active=True),
            cards=HomeCard.objects.filter(is_active=True).select_related("storage_config"),
        )
        return ctx


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "core/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        groups = group_widgets(collect_widgets(self.request))
        ctx["stats"] = groups["stat"]
        ctx["boxes"] = groups["box"]
        ctx["quick_actions"] = get_quick_actions(self.request.user)
        return ctx


# ---------------------------------------------------------------- تنظیمات مجموعه
class KennelSettingsForm(StyledModelForm):
    class Meta:
        model = KennelSettings
        fields = [
            "name", "name_en", "short_description", "logo_url", "default_generations",
            "hero_image_mobile", "hero_image_desktop",
            "about_title", "full_description", "about_image_url",
            "rules_title", "rules_html",
            "phone", "email", "whatsapp", "telegram", "instagram", "address", "working_hours", "map_url",
        ]
        widgets = {
            "short_description": forms.Textarea(attrs={"rows": 2}),
            "full_description": forms.Textarea(attrs={"rows": 8}),
            "address": forms.Textarea(attrs={"rows": 2}),
            "hero_image_mobile": forms.HiddenInput(),
            "hero_image_desktop": forms.HiddenInput(),
            "rules_html": forms.Textarea(attrs={"rows": 14}),
        }

    def clean_rules_html(self):
        from apps.blog.sanitize import sanitize_html

        return sanitize_html(self.cleaned_data.get("rules_html", ""))


class KennelSettingsView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    form_class = KennelSettingsForm
    template_name = "core/settings.html"
    success_url = reverse_lazy("core:settings")

    def get_object(self, queryset=None):
        return KennelSettings.load()

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cards"] = HomeCard.objects.select_related("storage_config")
        ctx["counters"] = HomeCounter.objects.all()
        from apps.core.models import HomeFAQ

        ctx["home_faq_count"] = HomeFAQ.objects.count()
        ctx["home_faqs"] = HomeFAQ.objects.all()[:4]
        from django.urls import reverse as _r

        ctx["editor_api"] = {
            "upload": _r("blog:api_media_upload"), "browse": _r("blog:api_media_browse"),
            "embed": _r("blog:api_embed"), "category": _r("blog:api_category"),
        }
        return ctx


SETTINGS_URL = reverse_lazy("core:settings")


class HomeCardForm(StyledModelForm):
    class Meta:
        model = HomeCard
        fields = ["title", "text", "image", "image_url", "sort_order", "is_active"]


class HomeCounterForm(StyledModelForm):
    class Meta:
        model = HomeCounter
        fields = ["title", "number", "suffix", "sort_order", "is_active"]


class _ItemMixin(AdminRequiredMixin):
    template_name = "core/home_item_form.html"
    success_url = SETTINGS_URL
    item_label = ""

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["item_label"] = self.item_label
        ctx["cancel_url"] = reverse("core:settings")
        return ctx


class _CardMixin(_ItemMixin):
    model = HomeCard
    form_class = HomeCardForm
    item_label = "کارت صفحهٔ اصلی"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["has_upload"] = True
        ctx["storage_label"] = active_label()
        return ctx

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except Exception as exc:  # noqa: BLE001 — خطای S3/شبکه به‌جای صفحهٔ ۵۰۰
            form.add_error(None, f"ذخیرهٔ عکس ناموفق بود ({type(exc).__name__}). تنظیمات سرور S3 را در /admin/ بررسی کنید.")
            return self.form_invalid(form)


class HomeCardCreateView(_CardMixin, CreateView):
    def form_valid(self, form):
        response = super().form_valid(form)
        if form.errors:
            return response
        messages.success(self.request, "کارت اضافه شد.")
        return response


class HomeCardUpdateView(_CardMixin, UpdateView):
    def form_valid(self, form):
        response = super().form_valid(form)
        if form.errors:
            return response
        messages.success(self.request, "کارت ذخیره شد.")
        return response


class HomeCardDeleteView(AdminRequiredMixin, DeleteView):
    model = HomeCard
    template_name = "pedigree/confirm_delete.html"
    success_url = SETTINGS_URL

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("core:settings")
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "کارت حذف شد.")
        return response


class _CounterMixin(_ItemMixin):
    model = HomeCounter
    form_class = HomeCounterForm
    item_label = "شمارنده"


class HomeCounterCreateView(_CounterMixin, SuccessMessageMixin, CreateView):
    success_message = "شمارنده اضافه شد."


class HomeCounterUpdateView(_CounterMixin, SuccessMessageMixin, UpdateView):
    success_message = "شمارنده ذخیره شد."


class HomeCounterDeleteView(HomeCardDeleteView):
    model = HomeCounter

    def form_valid(self, form):
        response = super(HomeCardDeleteView, self).form_valid(form)
        messages.success(self.request, "شمارنده حذف شد.")
        return response
