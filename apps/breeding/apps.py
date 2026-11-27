from django.apps import AppConfig


class BreedingConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.breeding"
    label = "breeding"
    verbose_name = "مدیریت پرورش"

    def ready(self):
        from apps.core.dashboard import register_dashboard_provider
        from apps.core.navigation import NavItem, register_nav

        from .dashboard import breeding_widgets

        register_dashboard_provider(breeding_widgets)
        register_nav(NavItem("جفت‌گیری‌ها", "breeding:mating_list", icon="heart", order=15, match_prefix="/breeding/"))
