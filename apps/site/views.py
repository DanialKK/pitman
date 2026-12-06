from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db.models import Prefetch
from django.conf import settings
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET
from django.views import View
from django.views.generic import DetailView, ListView, RedirectView, TemplateView

from apps.blog.selectors import categories_with_counts, get_live_post, live_posts, posts_in_category, related_posts
from apps.comments.spam import RateLimited, check_rate, check_token, client_ip, ip_hash, make_token
from apps.contact.models import ContactMessage
from apps.contact.services import create_message
from apps.core.models import HomeCard, HomeCounter, HomeFAQ, KennelSettings
from apps.pedigree.models import Breed, Dog, Variety
from apps.pedigree.selectors import group_dogs_by_breed, group_dogs_by_variety, public_dog_by_code, public_dogs, split_dogs_by_role
from apps.pedigree.services.codes import normalize_code
from apps.pedigree.public_profile import build_public_profile

from .forms import PublicContactForm

HOME_LATEST_COUNT = 5  # تعداد کارت در هر ردیفِ «آخرین‌ها» در صفحهٔ اصلی


def first_cover_url(dogs):
    """آدرس عکس اصلی اولین سگ عمومی که عکس دارد (برای og:image)؛ وگرنه خالی."""
    for dog in dogs:
        cover = dog.cover_photo
        if cover and cover.preview_url:
            return cover.preview_url
    return ""


class PublicSiteMixin:
    """Provides shared public header/menu/footer context for visitor-facing views."""

    def get_public_context(self):
        return {
            "kennel": KennelSettings.load(),
            "menu_breeds": Breed.objects.filter(is_active=True)
            .prefetch_related(
                Prefetch(
                    "varieties",
                    queryset=Variety.objects.filter(is_active=True).order_by("sort_order", "name"),
                    to_attr="active_varieties",
                )
            )
            .order_by("sort_order", "name"),
            "menu_categories": categories_with_counts(),
        }

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        for key, value in self.get_public_context().items():
            ctx.setdefault(key, value)
        return ctx


class HomeView(PublicSiteMixin, TemplateView):
    """Public home page using KennelSettings, HomeCounter, HomeCard, and HomeFAQ."""

    template_name = "site/home.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            counters=HomeCounter.objects.filter(is_active=True),
            cards=HomeCard.objects.filter(is_active=True).select_related("storage_config"),
            faqs=HomeFAQ.objects.filter(is_active=True),
            # ردیف‌های «آخرین‌ها»: فقط از سلکتورهای عمومی (نوشتهٔ منتشرشده / سگ is_public)، جدیدترین اول
            latest_posts=list(live_posts().order_by("-published_at", "-id")[:HOME_LATEST_COUNT]),
            latest_dogs=list(public_dogs().order_by("-created_at", "-id")[:HOME_LATEST_COUNT]),
        )
        return ctx


def build_groups(grouped, url_for, link_label):
    """گروه‌های آماده برای site/dog_listing.html (هم همهٔ سگ‌ها هم صفحهٔ نژاد): عنوان، لینک صفحهٔ گروه و سگ‌ها."""
    return [
        {
            "title": obj.name if obj else "سایر سگ‌ها",
            "url": url_for(obj) if obj else "",
            "link_label": link_label,
            "dogs": dogs,
        }
        for obj, dogs in grouped.items()
    ]


class DogListView(PublicSiteMixin, TemplateView):
    """All public dogs grouped by breed; each breed links to its page (same layout as the breed page)."""

    template_name = "site/dog_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        grouped = group_dogs_by_breed(public_dogs())
        breed_url = lambda breed: reverse("site:breed_detail", args=[breed.slug])  # noqa: E731
        ctx.update(
            chips=[{"name": b.name, "url": breed_url(b)} for b in ctx["menu_breeds"]],
            chips_title="نژادها",
            groups=build_groups(grouped, breed_url, "مشاهدهٔ صفحهٔ نژاد"),
            groups_label="سگ‌ها بر اساس نژاد",
            empty_text="در حال حاضر سگی منتشر نشده است.",
            og_cover=first_cover_url(d for dogs in grouped.values() for d in dogs),
        )
        return ctx


class BreedDetailView(PublicSiteMixin, TemplateView):
    """Public breed page listing its active subtypes and public dogs grouped by subtype."""

    template_name = "site/breed_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        breed = get_object_or_404(Breed, slug=self.kwargs["slug"], is_active=True)
        varieties = list(breed.varieties.filter(is_active=True).order_by("sort_order", "name"))
        grouped = group_dogs_by_variety(public_dogs(breed=breed))
        ctx.update(
            breed=breed,
            varieties=varieties,
            grouped_dogs=grouped,
            chips=[{"name": v.name, "url": reverse("site:variety_detail", args=[breed.slug, v.slug])} for v in varieties],
            chips_title="زیررده‌ها",
            groups=build_groups(
                grouped,
                lambda v: reverse("site:variety_detail", args=[breed.slug, v.slug]),
                "مشاهدهٔ صفحهٔ زیررده",
            ),
            groups_label="سگ‌ها بر اساس زیررده",
            empty_text="در حال حاضر سگی در این نژاد ثبت عمومی نشده است.",
            og_cover=first_cover_url(d for dogs in grouped.values() for d in dogs),
        )
        return ctx


class VarietyDetailView(PublicSiteMixin, TemplateView):
    """Public subtype page: breeders row, puppies row, descriptions, and VarietyFAQ."""

    template_name = "site/variety_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        variety = get_object_or_404(
            Variety.objects.select_related("breed"),
            slug=self.kwargs["slug"],
            breed__slug=self.kwargs["breed_slug"],
            is_active=True,
            breed__is_active=True,
        )
        dogs = list(public_dogs(variety=variety))
        role_groups = split_dogs_by_role(dogs)
        ctx.update(
            variety=variety,
            breed=variety.breed,
            breeders=role_groups["breeders"],
            puppies=role_groups["puppies"],
            others=role_groups["others"],
            faqs=variety.faqs.filter(is_active=True),
            og_cover=first_cover_url(dogs),
        )
        return ctx


class DogDetailView(PublicSiteMixin, DetailView):
    """Public profile for a dog marked is_public=True. Only whitelisted data reaches the template."""

    template_name = "site/dog_detail.html"
    context_object_name = "dog"

    def get_queryset(self):
        return public_dogs().select_related("bloodline")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        dog = self.object
        gens = min(KennelSettings.load().default_generations, 4)
        media = list(dog.media.all())
        ctx.update(
            profile=build_public_profile(dog, gens),
            photos=[m for m in media if m.kind == "photo"],
            videos=[m for m in media if m.kind == "video"],
        )
        return ctx


class LegacyBreedRedirectView(RedirectView):
    """/breeds/<pk>/ قدیمی → ۳۰۱ به آدرس اسلاگی (نژاد ناموجود/غیرفعال: ۴۰۴)."""

    permanent = True

    def get_redirect_url(self, *args, **kwargs):
        breed = get_object_or_404(Breed, pk=kwargs["pk"], is_active=True)
        return reverse("site:breed_detail", args=[breed.slug])


class LegacyVarietyRedirectView(RedirectView):
    """/breeds/<pk>/varieties/<pk>/ قدیمی → ۳۰۱ به آدرس اسلاگی."""

    permanent = True

    def get_redirect_url(self, *args, **kwargs):
        variety = get_object_or_404(
            Variety.objects.select_related("breed"),
            pk=kwargs["pk"], breed_id=kwargs["breed_pk"], is_active=True, breed__is_active=True,
        )
        return reverse("site:variety_detail", args=[variety.breed.slug, variety.slug])


class LegacyDogRedirectView(RedirectView):
    """/dog/<pk>/ قدیمی → ۳۰۱ به آدرس اسلاگی (سگ غیرعمومی: ۴۰۴ مثل قبل)."""

    permanent = True

    def get_redirect_url(self, *args, **kwargs):
        dog = get_object_or_404(public_dogs(), pk=kwargs["pk"])
        return reverse("site:dog_detail", args=[dog.slug])


class BlogListView(PublicSiteMixin, ListView):
    """Public blog listing with optional category filter and search."""

    template_name = "site/blog_list.html"
    context_object_name = "posts"
    paginate_by = 12

    def get_queryset(self):
        self.selected_category = None
        slug = self.kwargs.get("slug") or self.request.GET.get("category", "").strip()
        if slug:
            qs, self.selected_category = posts_in_category(slug)
            if self.selected_category is None:
                raise Http404
        else:
            qs = live_posts()
        q = self.request.GET.get("q", "").strip()
        if q:
            qs = qs.search(q)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx.update(
            selected_category=self.selected_category,
            q=self.request.GET.get("q", "").strip(),
            querystring=params.urlencode(),
        )
        return ctx


class BlogDetailView(PublicSiteMixin, View):
    """Public blog post page with old-slug redirect, PostFAQ, and approved comments."""

    template_name = "site/post_detail.html"

    def get(self, request, slug):
        post, redirect_to = get_live_post(slug)
        if redirect_to:
            return redirect("site:post_detail", slug=redirect_to, permanent=True)
        if post is None:
            raise Http404
        ctx = self.get_public_context()
        ctx.update(
            post=post,
            faqs=post.faqs.filter(is_active=True),
            related=related_posts(post),
        )
        return render(request, self.template_name, ctx)


class MenuBlogPostsView(View):
    """HTMX partial returning up to 3 random live posts for the selected category in the menu."""

    def get(self, request):
        slug = request.GET.get("category", "").strip()
        if slug:
            qs, category = posts_in_category(slug)
        else:
            qs, category = live_posts(), None
        posts = list(qs.order_by("?")[:3])
        return render(request, "site/_menu_posts.html", {"posts": posts, "category": category})


class RulesView(PublicSiteMixin, TemplateView):
    """Public rules page; the text is written in the panel (settings) with the full blog editor."""

    template_name = "site/rules.html"


class ContactView(PublicSiteMixin, View):
    """Public Contact Us page saving ContactMessage entries."""

    template_name = "site/contact.html"
    RATE_WINDOWS = ((600, 3), (86400, 10))
    RATE_MESSAGE = "تعداد پیام‌های ارسالی شما زیاد است؛ لطفاً کمی بعد دوباره تلاش کنید."

    def _selected_dog(self, request):
        raw = request.GET.get("dog") or request.POST.get("dog")
        if not raw or not str(raw).isdigit():
            return None
        dog = Dog.objects.filter(pk=int(raw), is_public=True).first()
        if dog and dog.show_contact_button:
            return dog
        return None

    def get(self, request):
        dog = self._selected_dog(request)
        initial = {"token": make_token()}
        if dog:
            initial["subject"] = f"استعلام دربارهٔ {dog.name}"
        ctx = self.get_public_context()
        ctx.update(form=PublicContactForm(initial=initial), selected_dog=dog)
        return render(request, self.template_name, ctx)

    def post(self, request):
        dog = self._selected_dog(request)
        form = PublicContactForm(request.POST)
        if form.is_valid():
            if form.cleaned_data.get("website"):
                messages.success(request, "پیام شما ثبت شد. در صورت نیاز با شما تماس می‌گیریم.")
                return redirect("site:contact")
            ok, err = check_token(form.cleaned_data.get("token", ""))
            if not ok:
                form.add_error(None, err)
            else:
                try:
                    check_rate(
                        ip_hash(client_ip(request)),
                        prefix="contact",
                        windows=self.RATE_WINDOWS,
                        message=self.RATE_MESSAGE,
                    )
                    create_message(
                        name=form.cleaned_data["name"],
                        phone=form.cleaned_data.get("phone", ""),
                        email=form.cleaned_data.get("email", ""),
                        subject=form.cleaned_data.get("subject", ""),
                        message=form.cleaned_data["message"],
                        source=ContactMessage.Source.DOG_BUTTON if dog else ContactMessage.Source.CONTACT_PAGE,
                        dog=dog,
                    )
                except RateLimited as exc:
                    form.add_error(None, str(exc))
                except ValidationError as exc:
                    form.add_error(None, exc.message if hasattr(exc, "message") else "; ".join(exc.messages))
                else:
                    messages.success(request, "پیام شما با موفقیت ارسال شد. به‌زودی با شما تماس می‌گیریم.")
                    return redirect("site:contact")
        ctx = self.get_public_context()
        ctx.update(form=form, selected_dog=dog)
        return render(request, self.template_name, ctx)


class TrackView(PublicSiteMixin, TemplateView):
    """Lookup and tracking: the visitor types a dog's identification code and is sent to its public profile."""

    template_name = "site/track.html"

    def get(self, request, *args, **kwargs):
        raw = request.GET.get("code", "").strip()
        if not raw:
            return super().get(request, *args, **kwargs)
        code = normalize_code(raw)
        if code is None:
            return self.render_to_response(self.get_context_data(entered=raw[:40], invalid=True))
        return redirect("site:track_detail", code=code)


class TrackDetailView(PublicSiteMixin, TemplateView):
    """
    Stable address printed in QR codes: /track/<code>/. Sends the visitor to the public dog profile.
    A non-public dog and an unknown code get the same "does not exist" page, so nothing leaks.
    """

    template_name = "site/track_not_found.html"

    def get(self, request, code, *args, **kwargs):
        normalized = normalize_code(code)
        if normalized and normalized != code:  # lowercase / dashes -> canonical address
            return redirect("site:track_detail", code=normalized)
        dog = public_dog_by_code(normalized)
        if dog is None:
            ctx = self.get_context_data(entered=code[:40])
            return self.render_to_response(ctx, status=404)
        return redirect("site:dog_detail", slug=dog.slug)


# مسیرهای فقط‌پنل (نیازمند ورود). «/breeds/$» فقط فهرست پنل است؛ صفحهٔ عمومی /breeds/<slug>/ مجاز می‌ماند.
ROBOTS_DISALLOW = (
    "/admin/", "/accounts/", "/messages/", "/comments/", "/api/", "/breeding/", "/events/", "/reports/",
    "/track/", "/articles/menu-posts/",
    "/blog/", "/dashboard/", "/settings/", "/faq/",
    "/dogs/", "/sales/", "/litters/", "/people/", "/lookups/", "/breeds/$",
)


@require_GET
def robots_txt(request):
    path = reverse("sitemap")
    base = settings.PUBLIC_BASE_URL
    sitemap_url = f"{base}{path}" if base else request.build_absolute_uri(path)
    lines = ["User-agent: *", "Allow: /"]
    lines += [f"Disallow: {p}" for p in ROBOTS_DISALLOW]
    lines += ["", f"Sitemap: {sitemap_url}", ""]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
