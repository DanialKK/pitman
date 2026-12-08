from django.apps import AppConfig


class ContactConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.contact"
    label = "contact"
    verbose_name = "پیام‌ها"

    def ready(self):
        from apps.core.dashboard import register_dashboard_provider
        from apps.core.navigation import NavItem, register_nav

        from .dashboard import contact_widgets
        from .services import unread_count

        register_dashboard_provider(contact_widgets)
        register_nav(NavItem("پیام‌ها", "contact:message_list", icon="mail", order=35, min_role="editor",
                             match_prefix="/panel/messages/", badge=lambda request: unread_count()))
