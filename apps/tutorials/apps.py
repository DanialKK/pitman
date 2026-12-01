from django.apps import AppConfig


class TutorialsConfig(AppConfig):
    """
    قدیمی (Legacy): بخش «آموزش» جایگزین شده با اپ وبلاگ (apps.blog).
    فقط مدل و مایگریشن‌ها برای انتقال داده نگه داشته شده‌اند (apps.blog migration 0003).
    بعد از اطمینان از انتقال، می‌شود این اپ را از INSTALLED_APPS برداشت.
    """

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tutorials"
    label = "tutorials"
    verbose_name = "آموزش (قدیمی)"
