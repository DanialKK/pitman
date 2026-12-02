from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("apps.accounts.urls")),
    path("", include("apps.site.urls")),
    path("", include("apps.core.urls")),
    path("", include("apps.pedigree.urls")),
    path("blog/", include("apps.blog.urls")),
    path("messages/", include("apps.contact.urls")),
    path("comments/", include("apps.comments.urls")),
    # اسکلت اپ‌های بعدی:
    path("breeding/", include("apps.breeding.urls")),
    path("events/", include("apps.events.urls")),
    path("reports/", include("apps.reports.urls")),
    path("api/", include("apps.api.urls")),
]

# فایل‌های آپلودی محلی فقط در حالت توسعه از خود جنگو سرو می‌شوند
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
