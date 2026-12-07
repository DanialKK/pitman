from django import forms
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from apps.filestore.services import active_label

from .dashboard import collect_widgets, get_quick_actions, group_widgets
from .forms import StyledModelForm
from .mixins import AdminRequiredMixin, SuccessMessageMixin
from .models import HomeCard, HomeCounter, KennelSettings, Sponsor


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
    # CharField تا بشود کد کامل <iframe> را هم چسباند؛ آدرس src در clean_map_url بیرون کشیده می‌شود.
    map_url = forms.CharField(
        label=KennelSettings._meta.get_field("map_url").verbose_name, required=False,
        help_text=KennelSettings._meta.get_field("map_url").help_text,
        widget=forms.Textarea(attrs={"rows": 3, "dir": "ltr", "placeholder": '<iframe src="https://www.google.com/maps/embed?pb=..."></iframe>'}),
    )

    class Meta:
        model = KennelSettings
        fields = [
            "name", "name_en", "short_description", "logo_image", "title_graphic", "default_generations",
            "hero_image_mobile", "hero_image_desktop",
            "about_title", "full_description", "about_image",
            "rules_title", "rules_html",
            "phone", "email", "whatsapp", "telegram", "instagram", "address", "working_hours", "map_url",
        ]
        widgets = {
            "short_description": forms.Textarea(attrs={"rows": 2}),
            "full_description": forms.Textarea(attrs={"rows": 8}),
            "address": forms.Textarea(attrs={"rows": 2}),
            "hero_image_mobile": forms.HiddenInput(),
            "hero_image_desktop": forms.HiddenInput(),
            "logo_image": forms.HiddenInput(),
            "title_graphic": forms.HiddenInput(),
            "about_image": forms.HiddenInput(),
            "rules_html": forms.Textarea(attrs={"rows": 14}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # عکس زمینهٔ «معرفی ما» الزامی است (کاشی تکرارشونده پشت کل بخش).
        self.fields["about_image"].required = True
        self.fields["about_image"].error_messages["required"] = "عکس زمینهٔ «معرفی ما» الزامی است؛ از کتابخانهٔ رسانه انتخاب یا آپلود کنید."

    def clean_map_url(self):
        from apps.core.maps import extract_map_embed_url

        raw = (self.cleaned_data.get("map_url") or "").strip()
        if not raw:
            return ""
        url = extract_map_embed_url(raw)
        if not url:
            raise forms.ValidationError(
                "این آدرس فریم نقشهٔ گوگل نیست. در Google Maps از «Share» ← «Embed a map» کد را کپی کنید "
                "(آدرس باید با https://www.google.com/maps/embed شروع شود؛ لینک معمولی یا کوتاه‌شده کار نمی‌کند)."
            )
        if len(url) > 1000:
            raise forms.ValidationError("آدرس فریم از ۱۰۰۰ نویسه بلندتر است.")
        return url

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
        ctx["sponsors"] = Sponsor.objects.select_related("storage_config")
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
        fields = ["title", "text", "image", "image_url", "button_label", "button_url", "sort_order", "is_active"]


class SponsorForm(StyledModelForm):
    class Meta:
        model = Sponsor
        fields = ["image", "hover_text", "sort_order", "is_active"]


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


class _SponsorMixin(_CardMixin):
    model = Sponsor
    form_class = SponsorForm
    item_label = "لوگوی اسپانسر"


class SponsorCreateView(_SponsorMixin, CreateView):
    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.errors:
            messages.success(self.request, "لوگو اضافه شد.")
        return response


class SponsorUpdateView(_SponsorMixin, UpdateView):
    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.errors:
            messages.success(self.request, "لوگو ذخیره شد.")
        return response


class SponsorDeleteView(HomeCardDeleteView):
    model = Sponsor

    def form_valid(self, form):
        response = super(HomeCardDeleteView, self).form_valid(form)
        messages.success(self.request, "لوگو حذف شد.")
        return response
