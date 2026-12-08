from django.apps import AppConfig


class BlogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.blog"
    label = "blog"
    verbose_name = "وبلاگ"

    def ready(self):
        from apps.core.dashboard import register_quick_action
        from apps.core.navigation import NavItem, register_nav

        from . import signals  # noqa: F401

        register_nav(NavItem("وبلاگ", "blog:post_list", icon="pen", order=40, match_prefix="/panel/blog/"))
        register_quick_action("نوشتهٔ جدید", "blog:post_create", order=40)
