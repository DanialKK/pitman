from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from django.views.generic import TemplateView, UpdateView

from .dashboard import collect_widgets
from .forms import StyledModelForm
from .mixins import AdminRequiredMixin, SuccessMessageMixin
from .models import KennelSettings


class DashboardView(LoginRequiredMixin, TemplateView):
    template_name = "core/dashboard.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["widgets"] = collect_widgets(self.request)
        return ctx


class KennelSettingsForm(StyledModelForm):
    class Meta:
        model = KennelSettings
        fields = ["name", "name_en", "phone", "address", "logo_url", "default_generations"]


class KennelSettingsView(AdminRequiredMixin, SuccessMessageMixin, UpdateView):
    form_class = KennelSettingsForm
    template_name = "core/settings.html"
    success_url = reverse_lazy("core:settings")

    def get_object(self, queryset=None):
        return KennelSettings.load()
