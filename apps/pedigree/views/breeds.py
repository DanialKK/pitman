from django.core.paginator import Paginator
from django.db.models import Count
from django.views.generic import TemplateView

from apps.core.mixins import RoleRequiredMixin

from ..models import Breed, Dog, Variety
from ..selectors import media_prefetch


def _int_or_none(value):
    return int(value) if value and str(value).isdigit() else None


class BreedBrowseView(RoleRequiredMixin, TemplateView):
    """
    منوی «نژادها»: درخت نژاد ← زیررده‌ها (با تعداد سگ)؛ با انتخاب هر کدام سگ‌های مربوطش باز می‌شوند.

      /panel/breeds/?breed=<id>                 همهٔ سگ‌های یک نژاد
      /panel/breeds/?breed=<id>&variety=<id>    سگ‌های یک زیررده
      /panel/breeds/?breed=<id>&variety=none    سگ‌های آن نژاد که زیررده ندارند
      /panel/breeds/?breed=none                 سگ‌هایی که نژاد ندارند
    """

    template_name = "pedigree/breed_browse.html"
    paginate_by = 24

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        req = self.request.GET

        breeds = list(Breed.objects.annotate(dog_count=Count("dogs", distinct=True)))
        varieties = Variety.objects.annotate(dog_count=Count("dogs", distinct=True))
        by_breed: dict[int, list] = {}
        for v in varieties:
            by_breed.setdefault(v.breed_id, []).append(v)
        no_variety = dict(
            Dog.objects.filter(breed__isnull=False, variety__isnull=True)
            .values_list("breed_id").annotate(n=Count("id"))
        )
        no_breed_count = Dog.objects.filter(breed__isnull=True).count()

        breed_param = req.get("breed")
        selected_none = breed_param == "none"
        selected_breed = next((b for b in breeds if b.pk == _int_or_none(breed_param)), None)
        selected_variety, variety_none = None, False
        if selected_breed:
            if req.get("variety") == "none":
                variety_none = True
            else:
                vid = _int_or_none(req.get("variety"))
                selected_variety = next((v for v in by_breed.get(selected_breed.pk, []) if v.pk == vid), None)

        tree = [
            {
                "breed": b,
                "varieties": by_breed.get(b.pk, []),
                "no_variety_count": no_variety.get(b.pk, 0),
                "is_open": selected_breed is not None and selected_breed.pk == b.pk,
            }
            for b in breeds
        ]

        dogs_page = None
        has_selection = bool(selected_breed or selected_none)
        if has_selection:
            qs = Dog.objects.select_related("breed", "variety").prefetch_related(media_prefetch())
            if selected_none:
                qs = qs.filter(breed__isnull=True)
            else:
                qs = qs.filter(breed=selected_breed)
                if selected_variety:
                    qs = qs.filter(variety=selected_variety)
                elif variety_none:
                    qs = qs.filter(variety__isnull=True)
            q = (req.get("q") or "").strip()
            if q:
                qs = qs.search(q)
            if req.get("status"):
                qs = qs.filter(status=req["status"])
            paginator = Paginator(qs.order_by("name"), self.paginate_by)
            dogs_page = paginator.get_page(req.get("page"))
            params = req.copy()
            params.pop("page", None)
            ctx.update(paginator=paginator, page_obj=dogs_page, querystring=params.urlencode())

        ctx.update(
            tree=tree, no_breed_count=no_breed_count, has_selection=has_selection,
            selected_breed=selected_breed, selected_none=selected_none,
            selected_variety=selected_variety, variety_none=variety_none,
            dogs=dogs_page, q=req.get("q", ""), status=req.get("status", ""),
            status_choices=Dog.Status.choices,
        )
        return ctx
