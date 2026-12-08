from django.contrib.auth import views as auth_views

from apps.core.models import KennelSettings


class LoginView(auth_views.LoginView):
    """ورود به پنل؛ فقط نام مجموعه را به قالب می‌دهد (context processor برای کاربر ناشناس خالی است)."""

    template_name = "registration/login.html"
    redirect_authenticated_user = True

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["kennel"] = KennelSettings.load()
        return ctx
