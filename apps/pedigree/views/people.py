from django.db.models import Count, Q
from django.urls import reverse, reverse_lazy
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.mixins import (
    AdminRequiredMixin, EditorRequiredMixin, NextUrlMixin, RoleRequiredMixin, SafeDeleteMixin,
    SuccessMessageMixin,
)

from ..forms import PersonForm
from ..models import Person


class PersonListView(RoleRequiredMixin, ListView):
    template_name = "pedigree/person_list.html"
    context_object_name = "people"
    paginate_by = 30

    def get_queryset(self):
        qs = Person.objects.annotate(dog_count=Count("ownerships", filter=Q(ownerships__to_date__isnull=True)))
        q = (self.request.GET.get("q") or "").strip()
        if q:
            qs = qs.filter(Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(city__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = self.request.GET.get("q", "")
        ctx["querystring"] = f"q={ctx['q']}" if ctx["q"] else ""
        return ctx


class PersonDetailView(RoleRequiredMixin, DetailView):
    model = Person
    template_name = "pedigree/person_detail.html"
    context_object_name = "person"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["ownerships"] = self.object.ownerships.select_related("dog").order_by("-from_date")
        return ctx


class PersonFormMixin:
    model = Person
    form_class = PersonForm
    template_name = "pedigree/person_form.html"

    def get_success_url(self):
        return self.get_next_url() or reverse("pedigree:person_detail", args=[self.object.pk])


class PersonCreateView(EditorRequiredMixin, NextUrlMixin, PersonFormMixin, SuccessMessageMixin, CreateView):
    success_message = "سرپرست ثبت شد."


class PersonUpdateView(EditorRequiredMixin, NextUrlMixin, PersonFormMixin, SuccessMessageMixin, UpdateView):
    pass


class PersonDeleteView(AdminRequiredMixin, SafeDeleteMixin, DeleteView):
    model = Person
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("pedigree:person_list")
    protected_message = "این سرپرست در سوابق سگ‌ها استفاده شده و حذف نمی‌شود."

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("pedigree:person_detail", args=[self.object.pk])
        return ctx
