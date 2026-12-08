from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from apps.site.sitemaps import sitemaps
from apps.site.views import robots_txt

# Every panel route lives under /panel/ (dashboard = /panel/, login = /panel/login/).
panel_patterns = [
    path("", include("apps.core.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.pedigree.urls")),
    path("blog/", include("apps.blog.urls")),
    path("messages/", include("apps.contact.urls")),
    path("breeding/", include("apps.breeding.urls")),
    path("events/", include("apps.events.urls")),
    path("reports/", include("apps.reports.urls")),
]

urlpatterns = [
    path("sitemap.xml", sitemap, {"sitemaps": sitemaps}, name="sitemap"),
    path("robots.txt", robots_txt, name="robots_txt"),
    path("admin/", admin.site.urls),
    path("api/", include("apps.api.urls")),
    path("panel/", include(panel_patterns)),
    # Public comment submit stays at /comments/submit/...; moderation is under /panel/comments/.
    path("", include("apps.comments.urls")),
    path("", include("apps.site.urls")),
]

# فایل‌های آپلودی محلی فقط در حالت توسعه از خود جنگو سرو می‌شوند
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
