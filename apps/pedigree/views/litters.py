from django.contrib import messages
from django.db.models import ProtectedError
from django.http import HttpResponseRedirect
from django.urls import reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin, RoleRequiredMixin, SuccessMessageMixin

from ..forms import LitterForm
from ..selectors import media_prefetch
from ..models import Litter
from ..services.inbreeding import coi_for_pair, coi_percent


class LitterListView(RoleRequiredMixin, ListView):
    template_name = "pedigree/litter_list.html"
    context_object_name = "litters"
    paginate_by = 30

    def get_queryset(self):
        return Litter.objects.select_related("sire", "dam").prefetch_related("puppies")


class LitterDetailView(RoleRequiredMixin, DetailView):
    template_name = "pedigree/litter_detail.html"
    context_object_name = "litter"

    def get_queryset(self):
        return Litter.objects.select_related("sire", "dam").prefetch_related("puppies__variety", media_prefetch("puppies__media"))

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["coi"] = coi_percent(coi_for_pair(self.object.sire_id, self.object.dam_id))
        return ctx


class LitterFormMixin:
    model = Litter
    form_class = LitterForm
    template_name = "pedigree/litter_form.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        # جفت‌گیری مرتبط (برای وصل‌کردن زایمان بعد از ذخیره)
        ctx["mating_id"] = self.request.POST.get("mating") or self.request.GET.get("mating") or ""
        return ctx


class LitterCreateView(EditorRequiredMixin, LitterFormMixin, SuccessMessageMixin, CreateView):
    success_message = "زایمان ثبت شد."

    def get_initial(self):
        initial = super().get_initial()
        for key in ("sire", "dam"):
            if self.request.GET.get(key):
                initial[key] = self.request.GET[key]
        return initial


    def form_valid(self, form):
        response = super().form_valid(form)
        from apps.breeding.services import link_litter_to_mating

        link_litter_to_mating(self.object, self.request.POST.get("mating"))
        return response


class LitterUpdateView(EditorRequiredMixin, LitterFormMixin, SuccessMessageMixin, UpdateView):
    pass


class LitterDeleteView(AdminRequiredMixin, DeleteView):
    model = Litter
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("pedigree:litter_list")

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
            messages.success(self.request, "زایمان حذف شد.")
            return response
        except ProtectedError:
            messages.error(self.request, "حذف ممکن نیست.")
            return HttpResponseRedirect(self.object.get_absolute_url())
