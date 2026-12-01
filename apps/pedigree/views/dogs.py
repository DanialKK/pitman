from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import ProtectedError
from django.http import Http404, HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from apps.core.mixins import (
    AdminRequiredMixin, EditorRequiredMixin, RoleRequiredMixin, SuccessMessageMixin,
)
from apps.core.models import KennelSettings

from .. import selectors
from ..forms import DogFilterForm, DogForm
from ..models import Dog, DogMedia, Litter
from ..services.inbreeding import coi_for_dog, coi_percent
from ..services.tree import MAX_GENERATIONS, build_pedigree, flatten_for_grid


class DogListView(RoleRequiredMixin, ListView):
    template_name = "pedigree/dog_list.html"
    context_object_name = "dogs"
    paginate_by = 24

    def get_queryset(self):
        self.filter_form = DogFilterForm(self.request.GET or None)
        params = self.filter_form.cleaned_data if self.filter_form.is_valid() else {}
        return selectors.dog_list(params)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.filter_form
        q = self.request.GET.copy()
        q.pop("page", None)
        ctx["querystring"] = q.urlencode()
        return ctx


class DogDetailView(RoleRequiredMixin, DetailView):
    template_name = "pedigree/dog_detail.html"
    context_object_name = "dog"

    def get_object(self, queryset=None):
        try:
            return selectors.dog_detail(self.kwargs["pk"])
        except Dog.DoesNotExist:
            raise Http404

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        dog = self.object
        gens = KennelSettings.load().default_generations
        root = build_pedigree(dog, min(gens, 3))
        from apps.breeding.services import dog_breeding_summary

        ctx.update(
            breeding=dog_breeding_summary(dog),
            current_ownership=dog.current_ownership,
            temperament=getattr(dog, "temperament", None),
            mini_cells=flatten_for_grid(root, min(gens, 3)),
            mini_generations=min(gens, 3),
            offspring=selectors.offspring(dog)[:50],
            siblings=selectors.siblings(dog)[:20],
            coi=coi_percent(coi_for_dog(dog)),
            photos=[m for m in dog.media.all() if m.kind == "photo"],
            videos=[m for m in dog.media.all() if m.kind == "video"],
        )
        return ctx


class DogFormMixin:
    model = Dog
    form_class = DogForm
    template_name = "pedigree/dog_form.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["lookup_links"] = [
            ("variety", "نژاد جدید"), ("bloodline", "خط خون جدید"), ("coat_color", "رنگ جدید"),
        ]
        ctx["lookup_slug_map"] = {"variety": "varieties", "bloodline": "bloodlines", "coat_color": "colors"}
        ctx["next_for_lookup"] = self.request.get_full_path()
        return ctx


class DogCreateView(EditorRequiredMixin, DogFormMixin, SuccessMessageMixin, CreateView):
    success_message = "سگ ثبت شد."

    def get_initial(self):
        initial = super().get_initial()
        for key in ("sire", "dam", "litter", "sex", "status"):
            if self.request.GET.get(key):
                initial[key] = self.request.GET[key]
        if initial.get("litter"):
            litter = Litter.objects.filter(pk=initial["litter"]).first()
            if litter:
                initial.setdefault("sire", litter.sire_id)
                initial.setdefault("dam", litter.dam_id)
                initial.setdefault("birth_date", litter.birth_date)
        return initial

    def form_valid(self, form):
        form.instance.created_by = self.request.user
        return super().form_valid(form)


class DogUpdateView(EditorRequiredMixin, DogFormMixin, SuccessMessageMixin, UpdateView):
    success_message = "تغییرات ذخیره شد."


class DogDeleteView(AdminRequiredMixin, DeleteView):
    model = Dog
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("pedigree:dog_list")

    def form_valid(self, form):
        try:
            response = super().form_valid(form)
            messages.success(self.request, "سگ حذف شد.")
            return response
        except ProtectedError:
            messages.error(self.request, "این سگ در زایمان‌ها یا سوابق دیگر استفاده شده و حذف نمی‌شود.")
            return HttpResponseRedirect(self.object.get_absolute_url())


class PedigreeChartView(RoleRequiredMixin, TemplateView):
    template_name = "pedigree/pedigree_chart.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        dog = get_object_or_404(Dog, pk=self.kwargs["pk"])
        default = KennelSettings.load().default_generations
        try:
            gens = int(self.request.GET.get("gen", default))
        except ValueError:
            gens = default
        gens = max(2, min(gens, MAX_GENERATIONS))
        root = build_pedigree(dog, gens)
        ctx.update(
            dog=dog, generations=gens, cells=flatten_for_grid(root, gens),
            total_rows=2 ** gens, gen_options=range(2, 7),
            coi=coi_percent(coi_for_dog(dog)),
            columns=range(1, gens + 2),
        )
        return ctx


class SetCoverView(EditorRequiredMixin, View):
    def post(self, request, dog_pk, pk):
        media = get_object_or_404(DogMedia, pk=pk, dog_id=dog_pk, kind=DogMedia.Kind.PHOTO)
        media.is_cover = True
        media.save()
        messages.success(request, "عکس اصلی تغییر کرد.")
        return redirect(reverse("pedigree:dog_detail", args=[dog_pk]) + "#media")


class SalesListView(RoleRequiredMixin, TemplateView):
    """سگ‌های قابل فروش: توله‌ها و مولدها، با کنترل دکمهٔ تماس هر سگ."""

    template_name = "pedigree/sales_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        dogs = list(selectors.sales_dogs())
        puppy_roles = (Dog.Role.PUPPY_FOR_SALE, Dog.Role.PUPPY_NOT_FOR_SALE)
        ctx["puppies"] = [d for d in dogs if d.role in puppy_roles]
        ctx["breeders"] = [d for d in dogs if d.role not in puppy_roles]
        ctx["contact_on"] = sum(1 for d in dogs if d.contact_button_enabled)
        ctx["total"] = len(dogs)
        return ctx


class DogToggleView(EditorRequiredMixin, View):
    """POST: روشن/خاموش‌کردن «قابل فروش» یا «دکمهٔ تماس» یک سگ (با رعایت قواعد)."""

    FLAGS = {"for_sale", "contact_button_enabled"}

    def post(self, request, pk, flag):
        if flag not in self.FLAGS:
            raise Http404
        dog = get_object_or_404(Dog, pk=pk)
        error = None
        if flag == "for_sale":
            if dog.for_sale:
                if dog.role == Dog.Role.PUPPY_FOR_SALE:
                    error = "این توله «برای فروش» است؛ برای حذف از فروش، کاربری‌اش را عوض کنید."
                else:
                    dog.for_sale = False
            elif dog.status != Dog.Status.IN_KENNEL:
                error = "فقط سگ‌هایی که در مجموعه هستند قابل فروش‌اند."
            elif dog.role == Dog.Role.PUPPY_NOT_FOR_SALE:
                error = "توله‌ی «غیرقابل فروش» را اول به «برای فروش» تغییر دهید."
            else:
                dog.for_sale = True
        else:
            if not dog.for_sale:
                error = "دکمهٔ تماس فقط برای سگ قابل فروش فعال می‌شود."
            else:
                dog.contact_button_enabled = not dog.contact_button_enabled
        if error:
            messages.error(request, error)
        else:
            dog.save()
            if flag == "for_sale":
                messages.success(request, "سگ قابل فروش شد." if dog.for_sale else "از فهرست فروش برداشته شد.")
            else:
                messages.success(request, "دکمهٔ تماس فعال شد." if dog.contact_button_enabled else "دکمهٔ تماس غیرفعال شد.")
        nxt = request.POST.get("next", "")
        if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
            return redirect(nxt)
        return redirect(dog.get_absolute_url())
