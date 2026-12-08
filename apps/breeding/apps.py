from django.apps import AppConfig


class BreedingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.breeding"
    label = "breeding"
    verbose_name = "مدیریت پرورش"

    def ready(self):
        from . import signals  # noqa: F401

        from apps.core.dashboard import register_dashboard_provider, register_quick_action
        from apps.core.navigation import NavItem, register_nav

        from .dashboard import breeding_widgets

        register_dashboard_provider(breeding_widgets)
        register_quick_action("ثبت جفت‌گیری", "breeding:mating_create", order=20)
        register_nav(NavItem("جفت‌گیری‌ها", "breeding:mating_list", icon="heart", order=15, match_prefix="/panel/breeding/"))
