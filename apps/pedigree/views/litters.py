from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import ProtectedError
from django.forms import formset_factory
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin, RoleRequiredMixin, SuccessMessageMixin

from ..forms import LitterForm, PuppyCommonForm, PuppyRowForm
from ..models import Dog, Litter
from ..selectors import media_prefetch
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
        return Litter.objects.select_related("sire", "dam").prefetch_related(
            "puppies__variety", media_prefetch("puppies__media")
        )

    def get_context_data(self, **kwargs):
        from apps.breeding.models import Mating

        ctx = super().get_context_data(**kwargs)
        ctx["coi"] = coi_percent(coi_for_pair(self.object.sire_id, self.object.dam_id))
        ctx["mating"] = Mating.objects.filter(litter=self.object).first()
        return ctx


class LitterFormMixin:
    model = Litter
    form_class = LitterForm
    template_name = "pedigree/litter_form.html"


class LitterCreateView(EditorRequiredMixin, LitterFormMixin, SuccessMessageMixin, CreateView):
    success_message = "زایمان ثبت شد. حالا می‌توانید توله‌ها را ثبت کنید."

    def get_initial(self):
        from apps.breeding.models import Mating

        initial = super().get_initial()
        for key in ("sire", "dam"):
            if self.request.GET.get(key):
                initial[key] = self.request.GET[key]
        mid = self.request.GET.get("mating")
        if mid and mid.isdigit():
            mating = Mating.objects.filter(pk=int(mid), litter__isnull=True).first()
            if mating:
                initial.update(mating=mating.pk, sire=mating.sire_id, dam=mating.dam_id, mating_date=mating.mated_on)
        return initial

    def get_success_url(self):
        # بعد از ثبت زایمان مستقیم به ثبت توله‌ها
        return reverse("pedigree:litter_puppies", args=[self.object.pk])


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


class LitterPuppiesView(EditorRequiredMixin, View):
    """ثبت دسته‌ای توله‌های یک زایمان (نام و جنسیت هر توله)؛ مشخصات والدین خودکار پر می‌شود."""

    template_name = "pedigree/litter_puppies.html"

    def dispatch(self, request, *args, **kwargs):
        self.litter = get_object_or_404(Litter.objects.select_related("sire", "dam"), pk=kwargs["pk"])
        return super().dispatch(request, *args, **kwargs)

    def _formset_class(self):
        existing = self.litter.puppies.count()
        remaining = max((self.litter.born_alive or 0) - existing, 0)
        return formset_factory(PuppyRowForm, extra=remaining or 1), existing, remaining

    def _render(self, request, formset, common, existing, remaining, status=200):
        from django.shortcuts import render

        return render(request, self.template_name, {
            "litter": self.litter, "formset": formset, "common": common,
            "existing": existing, "remaining": remaining,
        }, status=status)

    def get(self, request, pk):
        cls, existing, remaining = self._formset_class()
        return self._render(request, cls(), PuppyCommonForm(), existing, remaining)

    def post(self, request, pk):
        cls, existing, remaining = self._formset_class()
        formset, common = cls(request.POST), PuppyCommonForm(request.POST)
        if not (formset.is_valid() and common.is_valid()):
            return self._render(request, formset, common, existing, remaining, status=200)
        rows = [f.cleaned_data for f in formset if f.cleaned_data.get("name")]
        if not rows:
            messages.error(request, "حداقل یک توله را (نام و جنسیت) وارد کنید.")
            return self._render(request, formset, common, existing, remaining)
        alive = self.litter.born_alive
        if alive is not None and existing + len(rows) > alive:
            messages.error(request, f"تعداد توله‌ها ({existing + len(rows)}) از زنده‌متولد این زایمان ({alive}) بیشتر می‌شود.")
            return self._render(request, formset, common, existing, remaining)

        litter = self.litter
        parent = litter.dam if litter.dam.breed_id else litter.sire
        created, problems = [], []
        try:
            with transaction.atomic():
                for row in rows:
                    dog = Dog(
                        name=row["name"], sex=row["sex"], litter=litter, sire=litter.sire, dam=litter.dam,
                        birth_date=litter.birth_date, breed=parent.breed, variety=parent.variety,
                        role=common.cleaned_data.get("role") or "", status=Dog.Status.IN_KENNEL,
                        created_by=request.user,
                    )
                    try:
                        dog.full_clean()
                    except ValidationError as exc:
                        problems.append(f"{row['name']}: " + " ".join(exc.messages))
                        continue
                    dog.save()
                    created.append(dog)
                if problems:
                    raise ValidationError(problems)
        except ValidationError:
            for p in problems:
                messages.error(request, p)
            return self._render(request, formset, common, existing, remaining)
        messages.success(request, f"{len(created)} توله ثبت شد.")
        return redirect(litter.get_absolute_url())
