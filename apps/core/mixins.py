from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.exceptions import PermissionDenied
from django.db.models import ProtectedError
from django.http import HttpResponseRedirect
from django.utils.http import url_has_allowed_host_and_scheme

from apps.accounts.models import Role


class RoleRequiredMixin(LoginRequiredMixin):
    """
    کنترل دسترسی بر اساس نقش: viewer < editor < admin
    در ویو:  required_role = Role.EDITOR
    ویوهای فقط‌خواندنی پیش‌فرض viewer هستند.
    """

    required_role = Role.VIEWER

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated and not Role.at_least(
            request.user.role, self.required_role
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)


class EditorRequiredMixin(RoleRequiredMixin):
    required_role = Role.EDITOR


class AdminRequiredMixin(RoleRequiredMixin):
    required_role = Role.ADMIN


class NextUrlMixin:
    """بعد از ذخیره به ?next= برگرد (فقط آدرس‌های امن داخلی)."""

    def get_next_url(self):
        nxt = self.request.POST.get("next") or self.request.GET.get("next")
        if nxt and url_has_allowed_host_and_scheme(
            nxt, allowed_hosts={self.request.get_host()}
        ):
            return nxt
        return None

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["next_url"] = self.get_next_url() or ""
        return ctx


class SafeDeleteMixin:
    """حذف با پیام فارسی در صورت وجود وابستگی (ProtectedError)."""

    protected_message = "این مورد به رکوردهای دیگر وابسته است و حذف نمی‌شود."

    def form_valid(self, form):
        try:
            return super().form_valid(form)
        except ProtectedError:
            messages.error(self.request, self.protected_message)
            return HttpResponseRedirect(self.get_success_url())


class SuccessMessageMixin:
    success_message = "ذخیره شد."

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, self.success_message)
        return response
