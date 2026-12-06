"""داده‌های ساختاریافتهٔ JSON-LD برای صفحات عمومی. فقط فیلدهایی که واقعاً وجود دارند؛ هیچ داده‌ای ساخته نمی‌شود."""
import json

from django.core.validators import URLValidator
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils.html import strip_tags
from django.utils.safestring import mark_safe

from apps.core.templatetags.core_tags import abs_url

LANG = "fa-IR"
CTX = "https://schema.org"
_url_check = URLValidator(schemes=["http", "https"])


def _abs(request, path):
    return abs_url({"request": request}, path)


def _clean(data):
    """کلیدهای خالی (None، رشتهٔ خالی، فهرست خالی) را حذف می‌کند."""
    return {k: v for k, v in data.items() if v not in (None, "", [], {})}


def _same_as(kennel):
    """فقط مقدارهایی که لینک معتبر http(s) هستند (آیدی خالی به لینک تبدیل نمی‌شود)."""
    links = []
    for raw in (kennel.instagram, kennel.telegram):
        raw = (raw or "").strip()
        try:
            _url_check(raw)
        except ValidationError:
            continue
        links.append(raw)
    return links


def organization(kennel, request):
    name_en = (kennel.name_en or "").strip()
    return _clean({
        "@context": CTX, "@type": "Organization", "name": kennel.name,
        "alternateName": name_en if name_en and name_en != kennel.name else "",
        "url": _abs(request, reverse("site:home")),
        "logo": _abs(request, kennel.logo_src) if kennel.logo_src else "",
        "telephone": kennel.phone, "email": kennel.email,
        "address": {"@type": "PostalAddress", "streetAddress": kennel.address.strip()} if kennel.address.strip() else "",
        "sameAs": _same_as(kennel),
    })


def website(kennel, request):
    return {"@context": CTX, "@type": "WebSite", "name": kennel.name, "inLanguage": LANG,
            "url": _abs(request, reverse("site:home"))}


def breadcrumbs(items):
    """items: [(نام، آدرس مطلق)] دقیقاً مطابق مسیر قابل‌مشاهده."""
    return {"@context": CTX, "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i, "name": name, "item": url}
        for i, (name, url) in enumerate(items, start=1)
    ]}


def faq_page(faqs):
    faqs = list(faqs or [])
    if not faqs:
        return None
    return {"@context": CTX, "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": f.question,
         "acceptedAnswer": {"@type": "Answer", "text": f.answer}}
        for f in faqs
    ]}


def blog_posting(post, org, request):
    url = _abs(request, reverse("site:post_detail", args=[post.slug]))
    return _clean({
        "@context": CTX, "@type": "BlogPosting", "headline": post.title,
        "description": strip_tags(post.meta_description or post.summary),
        "image": _abs(request, post.cover.display_url) if post.cover_id else "",
        "datePublished": post.published_at.isoformat() if post.published_at else "",
        "dateModified": post.updated_at.isoformat(),
        "inLanguage": LANG,
        "mainEntityOfPage": {"@type": "WebPage", "@id": url},
        "author": {k: v for k, v in org.items() if k != "@context"},
        "publisher": {k: v for k, v in org.items() if k != "@context"},
    })


def dog_page(dog, request):
    cover = dog.cover_photo
    image = _abs(request, cover.display_url) if cover and cover.display_url else ""
    return _clean({
        "@context": CTX, "@type": "WebPage", "name": dog.name, "inLanguage": LANG,
        "url": _abs(request, reverse("site:dog_detail", args=[dog.slug])),
        "primaryImageOfPage": {"@type": "ImageObject", "url": image, "contentUrl": image} if image else "",
    })


# ---------------------------------------------------------------- ترکیب برای هر صفحه
def _home_crumb(request):
    return ("صفحهٔ اصلی", _abs(request, reverse("site:home")))


def _breed_crumbs(request, breed):
    return [_home_crumb(request), (breed.name, _abs(request, reverse("site:breed_detail", args=[breed.slug])))]


def _for_home(ctx, request):
    return [organization(ctx["kennel"], request), website(ctx["kennel"], request), faq_page(ctx.get("faqs"))]


def _for_breed(ctx, request):
    return [breadcrumbs(_breed_crumbs(request, ctx["breed"]))]


def _for_variety(ctx, request):
    breed, variety = ctx["breed"], ctx["variety"]
    url = _abs(request, reverse("site:variety_detail", args=[breed.slug, variety.slug]))
    return [breadcrumbs(_breed_crumbs(request, breed) + [(variety.name, url)]), faq_page(ctx.get("faqs"))]


def _for_post(ctx, request):
    post = ctx["post"]
    crumbs = [_home_crumb(request), ("وبلاگ", _abs(request, reverse("site:blog_list"))),
              (post.title, _abs(request, reverse("site:post_detail", args=[post.slug])))]
    return [blog_posting(post, organization(ctx["kennel"], request), request), breadcrumbs(crumbs), faq_page(ctx.get("faqs"))]


def _for_dog(ctx, request):
    dog = ctx["dog"]
    crumbs = [_home_crumb(request)]
    if dog.breed:
        crumbs += _breed_crumbs(request, dog.breed)[1:]
        if dog.variety:
            crumbs.append((dog.variety.name, _abs(request, reverse("site:variety_detail", args=[dog.breed.slug, dog.variety.slug]))))
    crumbs.append((dog.name, _abs(request, reverse("site:dog_detail", args=[dog.slug]))))
    return [dog_page(dog, request), breadcrumbs(crumbs)]


PAGES = {"home": _for_home, "breed": _for_breed, "variety": _for_variety, "post": _for_post, "dog": _for_dog}


def page_nodes(kind, ctx):
    """فهرست دیکشنری‌های JSON-LD یک صفحه (مقدارهای None حذف می‌شوند)."""
    nodes = PAGES[kind](ctx, ctx.get("request"))
    return [n for n in nodes if n]


def to_script(data):
    """<script type="application/ld+json"> امن: < > & و جداکننده‌های خط یونیکد escape می‌شوند (جلوگیری از XSS)."""
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    for ch, esc in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"), ("\u2028", "\\u2028"), ("\u2029", "\\u2029")):
        body = body.replace(ch, esc)
    return mark_safe(f'<script type="application/ld+json">{body}</script>')
