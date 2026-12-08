from django.apps import AppConfig


class PedigreeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.pedigree"
    label = "pedigree"
    verbose_name = "شجره‌نامه پیت‌بول"

    def ready(self):
        from . import signals  # noqa: F401

        from apps.core.dashboard import register_dashboard_provider, register_quick_action
        from apps.core.navigation import NavItem, register_nav

        from .dashboard import pedigree_widgets

        register_dashboard_provider(pedigree_widgets)
        register_quick_action("ثبت سگ", "pedigree:dog_create", order=10)
        register_quick_action("ثبت زایمان", "pedigree:litter_create", order=30)
        register_nav(NavItem("داشبورد", "core:dashboard", icon="home", order=0, match_prefix="/__none__"))
        register_nav(NavItem("سگ‌ها", "pedigree:dog_list", icon="paw", order=10, match_prefix="/panel/dogs/"))
        register_nav(NavItem("قابل فروش", "pedigree:sales_list", icon="tag", order=14, match_prefix="/panel/sales/"))
        register_nav(NavItem("نژادها", "pedigree:breed_browse", icon="tree", order=12, match_prefix="/panel/breeds/"))
        register_nav(NavItem("زایمان‌ها", "pedigree:litter_list", icon="litter", order=20, match_prefix="/panel/litters/"))
        register_nav(NavItem("سرپرست‌ها", "pedigree:person_list", icon="user", order=30, match_prefix="/panel/people/"))
        register_nav(
            NavItem("لیست‌های پایه", "pedigree:lookup_index", icon="list", order=80,
                    min_role="admin", match_prefix="/panel/lookups/")
        )
        register_nav(NavItem("تنظیمات مجموعه", "core:settings", icon="cog", order=90, min_role="admin"))
