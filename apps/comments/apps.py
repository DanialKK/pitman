from django.apps import AppConfig


class CommentsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.comments"
    label = "comments"
    verbose_name = "نظرات"

    def ready(self):
        from apps.core.dashboard import register_dashboard_provider
        from apps.core.navigation import NavItem, register_nav

        from . import signals  # noqa: F401
        from .dashboard import comments_widgets
        from .services import pending_count

        register_dashboard_provider(comments_widgets)
        register_nav(NavItem("نظرات", "comments:list", icon="chat", order=36, min_role="editor",
                             match_prefix="/panel/comments/", badge=lambda request: pending_count()))
