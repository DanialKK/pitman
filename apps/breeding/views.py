from django.contrib import messages
from django.db.models import ProtectedError, Q
from django.http import HttpResponseRedirect
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, FormView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin, RoleRequiredMixin

from . import services
from .forms import MatingCheckForm, MatingFilterForm, MatingForm
from .models import Mating


class MatingListView(RoleRequiredMixin, ListView):
    template_name = "breeding/mating_list.html"
    context_object_name = "matings"
    paginate_by = 30

    def get_queryset(self):
        self.filter_form = MatingFilterForm(self.request.GET or None)
        qs = Mating.objects.select_related("sire", "dam", "litter")
        if self.filter_form.is_valid():
            q, st = self.filter_form.cleaned_data["q"], self.filter_form.cleaned_data["status"]
            if q:
                qs = qs.filter(Q(sire__name__icontains=q) | Q(dam__name__icontains=q)
                               | Q(sire__call_name__icontains=q) | Q(dam__call_name__icontains=q))
            if st:
                qs = qs.filter(status=st)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.filter_form
        q = self.request.GET.copy()
        q.pop("page", None)
        ctx["querystring"] = q.urlencode()
        return ctx


class MatingDetailView(RoleRequiredMixin, DetailView):
    template_name = "breeding/mating_detail.html"
    context_object_name = "mating"

    def get_queryset(self):
        return Mating.objects.select_related("sire", "dam", "litter")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        m = self.object
        ctx["warnings"] = services.mating_warnings(m.sire, m.dam, m.mated_on)
        ctx["coi"] = f"{services.predicted_coi(m.sire, m.dam) * 100:.2f}%"
        return ctx


class MatingFormMixin:
    model = Mating
    form_class = MatingForm
    template_name = "breeding/mating_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        m = self.object
        for w in services.mating_warnings(m.sire, m.dam, m.mated_on):
            if w.level in ("danger", "warn"):
                messages.warning(self.request, w.text)
        return response


class MatingCreateView(EditorRequiredMixin, MatingFormMixin, CreateView):
    def get_initial(self):
        initial = super().get_initial()
        for key in ("sire", "dam"):
            if self.request.GET.get(key):
                initial[key] = self.request.GET[key]
        return initial

    def form_valid(self, form):
        messages.success(self.request, "جفت‌گیری ثبت شد.")
        return super().form_valid(form)


class MatingUpdateView(EditorRequiredMixin, MatingFormMixin, UpdateView):
    def form_valid(self, form):
        messages.success(self.request, "تغییرات ذخیره شد.")
        return super().form_valid(form)


class MatingDeleteView(AdminRequiredMixin, DeleteView):
    model = Mating
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("breeding:mating_list")

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
            messages.success(self.request, "جفت‌گیری حذف شد.")
            return response
        except ProtectedError:
            messages.error(self.request, "حذف ممکن نیست.")
            return HttpResponseRedirect(self.object.get_absolute_url())


class MatingCheckView(RoleRequiredMixin, FormView):
    """بررسی جفت‌گیری فرضی (قبل از ثبت): هشدارها و ضریب هم‌خونی توله‌ها."""

    template_name = "breeding/check.html"
    form_class = MatingCheckForm

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        if self.request.GET:
            kwargs["data"] = self.request.GET
        return kwargs

    def get(self, request, *args, **kwargs):
        form = self.get_form()
        ctx = self.get_context_data(form=form)
        if request.GET and form.is_valid():
            sire, dam, on = form.cleaned_data["sire"], form.cleaned_data["dam"], form.cleaned_data["on_date"]
            ctx.update(
                sire=sire, dam=dam, warnings=services.mating_warnings(sire, dam, on),
                coi=f"{services.predicted_coi(sire, dam) * 100:.2f}%",
                create_url=reverse("breeding:mating_create") + f"?sire={sire.pk}&dam={dam.pk}",
            )
        return self.render_to_response(ctx)
