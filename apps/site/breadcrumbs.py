"""One breadcrumb trail for the public dog tree: home / dogs / breed / variety / dog.

Views put `crumbs` in the context; `site/_breadcrumbs.html` renders it and `seo.py` builds the
JSON-LD from the same list, so the visible and the structured trail can never differ.
"""
from django.urls import reverse


def dog_tree_crumbs(breed=None, variety=None, dog=None):
    """[{"name", "url"}] from the home page down to the deepest given level (missing levels are skipped).

    The last item is the current page; the template renders it without a link.
    """
    items = [{"name": "صفحهٔ اصلی", "url": reverse("site:home")},
             {"name": "سگ‌ها", "url": reverse("site:dog_list")}]
    if breed is not None:
        items.append({"name": breed.name, "url": reverse("site:breed_detail", args=[breed.slug])})
        if variety is not None:
            items.append({"name": variety.name, "url": reverse("site:variety_detail", args=[breed.slug, variety.slug])})
    if dog is not None:
        items.append({"name": dog.name, "url": reverse("site:dog_detail", args=[dog.slug])})
    return items
