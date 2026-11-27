"""مدیریت لیست‌های پایه توسط مدیر (نژاد، رنگ، خط خون، آزمایش سلامت، ...)."""
from django.contrib import messages
from django.db.models import Count
from django.forms import Form, modelform_factory
from django.http import Http404
from django.shortcuts import redirect
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView, DeleteView, TemplateView, UpdateView

from apps.core.forms import StyledModelForm
from apps.accounts.models import Role
from apps.core.mixins import AdminRequiredMixin, NextUrlMixin, SafeDeleteMixin

from .. import models as m

# slug -> (model, عنوان جمع)
LOOKUPS = {
    "breeds": (m.Breed, "نژادها"),
    "varieties": (m.Variety, "زیررده‌ها"),
    "diseases": (m.Disease, "بیماری‌ها"),
    "bloodlines": (m.Bloodline, "خط‌های خون"),
    "colors": (m.CoatColor, "رنگ‌های مو"),
    "registries": (m.Registry, "مراجع ثبت"),
    "health-tests": (m.HealthTestType, "انواع آزمایش سلامت"),
    "personality-tags": (m.PersonalityTag, "برچسب‌های شخصیت"),
    "interests": (m.Interest, "علاقه‌مندی‌ها"),
}


# فهرست‌هایی که ویرایشگرها هم می‌توانند اضافه کنند (بقیه فقط مدیر)
LOOKUP_MIN_ROLE = {"diseases": Role.EDITOR}


def get_lookup(slug):
    try:
        return LOOKUPS[slug]
    except KeyError:
        raise Http404


class LookupIndexView(AdminRequiredMixin, TemplateView):
    template_name = "pedigree/lookup_index.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        hints = {
            "breeds": "مثل پیت‌بول، دوبرمن. اول نژاد را اینجا اضافه کنید.",
            "varieties": "زیررده‌ی یک نژاد (مثلاً بولی، ردنوز، اروپایی). هنگام افزودن مشخص می‌کنید برای کدام نژاد است.",
        }
        ctx["lookups"] = [
            (slug, title, model.objects.count(), hints.get(slug, ""))
            for slug, (model, title) in LOOKUPS.items()
        ]
        return ctx


class LookupMixin(AdminRequiredMixin):
    template_name = "pedigree/lookup_form.html"

    def dispatch(self, request, *args, **kwargs):
        self.slug = kwargs["slug"]
        self.model, self.title = get_lookup(self.slug)
        self.required_role = LOOKUP_MIN_ROLE.get(self.slug, Role.ADMIN)
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return self.model.objects.all()

    def get_form_class(self):
        fields = getattr(self.model, "FORM_FIELDS", "__all__")
        return modelform_factory(self.model, form=StyledModelForm, fields=fields)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(slug=self.slug, title=self.title)
        return ctx

    def get_success_url(self):
        return reverse("pedigree:lookup_list", args=[self.slug])


class LookupListView(LookupMixin, TemplateView):
    template_name = "pedigree/lookup_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        items = self.model.objects.all()
        if self.slug == "breeds":
            items = items.annotate(
                n_varieties=Count("varieties", distinct=True), n_dogs=Count("dogs", distinct=True)
            )
        elif self.slug == "varieties":
            items = items.select_related("breed").annotate(n_dogs=Count("dogs", distinct=True))
            breed_id = self.request.GET.get("breed")
            if breed_id and breed_id.isdigit():
                items = items.filter(breed_id=int(breed_id))
                ctx["current_breed"] = m.Breed.objects.filter(pk=int(breed_id)).first()
            ctx["breeds"] = m.Breed.objects.all()
        ctx["items"] = items
        return ctx


class LookupCreateView(NextUrlMixin, LookupMixin, CreateView):
    def get_initial(self):
        initial = super().get_initial()
        # افزودن زیررده با نژاد از قبل انتخاب‌شده: ?breed=<id>
        if self.slug == "varieties" and (self.request.GET.get("breed") or "").isdigit():
            initial["breed"] = int(self.request.GET["breed"])
        return initial

    def get_success_url(self):
        nxt = self.get_next_url()
        if nxt:
            return nxt
        if self.slug == "varieties" and getattr(self, "object", None):
            return reverse("pedigree:lookup_list", args=[self.slug]) + f"?breed={self.object.breed_id}"
        return super().get_success_url()

    def form_valid(self, form):
        messages.success(self.request, "اضافه شد.")
        return super().form_valid(form)


class LookupUpdateView(NextUrlMixin, LookupMixin, UpdateView):
    def get_success_url(self):
        return self.get_next_url() or super().get_success_url()

    def form_valid(self, form):
        messages.success(self.request, "ذخیره شد.")
        return super().form_valid(form)


class LookupDeleteView(SafeDeleteMixin, LookupMixin, DeleteView):
    template_name = "pedigree/confirm_delete.html"
    form_class = Form

    def get_form_class(self):  # فرم خالی تأیید حذف (نه فرم مدل)
        return Form
    protected_message = "این مورد روی سگ‌ها یا رکوردها استفاده شده؛ به‌جای حذف، آن را غیرفعال کنید."

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = self.get_success_url()
        return ctx
