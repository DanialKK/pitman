from django.apps import AppConfig


class TutorialsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.tutorials"
    label = "tutorials"
    verbose_name = "آموزش"

    def ready(self):
        from apps.core.navigation import NavItem, register_nav

        from . import signals  # noqa: F401

        register_nav(NavItem("آموزش", "tutorials:list", icon="video", order=40, match_prefix="/tutorials/"))
