from django import forms
from django.contrib import admin, messages

from .models import StorageConfig
from .services import test_connection


class StorageConfigForm(forms.ModelForm):
    secret_access_key = forms.CharField(
        label="Secret Key",
        required=False,
        widget=forms.PasswordInput(render_value=False, attrs={"autocomplete": "new-password"}),
        help_text="هنگام ویرایش، اگر خالی بگذارید مقدار قبلی حفظ می‌شود.",
    )

    class Meta:
        model = StorageConfig
        fields = "__all__"

    def clean_secret_access_key(self):
        value = self.cleaned_data.get("secret_access_key")
        if not value:
            if self.instance.pk:
                return self.instance.secret_access_key
            raise forms.ValidationError("Secret Key الزامی است.")
        return value


@admin.register(StorageConfig)
class StorageConfigAdmin(admin.ModelAdmin):
    form = StorageConfigForm
    list_display = ("name", "bucket_name", "endpoint_url", "is_active", "test_status", "last_test_at")
    list_filter = ("is_active",)
    readonly_fields = ("last_test_at", "last_test_ok", "last_test_message")
    actions = ["action_test", "action_activate", "action_deactivate_all"]
    fieldsets = (
        ("اتصال", {"fields": ("name", "endpoint_url", "region_name", "bucket_name", "access_key_id",
                              "secret_access_key", "addressing_style")}),
        ("مسیر و آدرس فایل‌ها", {"fields": ("key_prefix", "public_base_url", "signed_urls", "signed_url_expire_seconds")}),
        ("وضعیت", {"fields": ("is_active", "last_test_at", "last_test_ok", "last_test_message"),
                   "description": "ابتدا غیرفعال ذخیره کنید، در لیست «تست اتصال» را بزنید، سپس فعال کنید. "
                                  "تغییر سرور فعال فایل‌های قبلی را جابه‌جا نمی‌کند؛ آن‌ها همان‌جا که هستند می‌مانند."}),
    )

    @admin.display(description="تست", boolean=True)
    def test_status(self, obj):
        return obj.last_test_ok

    def changelist_view(self, request, extra_context=None):
        if request.method == "GET" and not StorageConfig.objects.filter(is_active=True).exists():
            messages.info(request, "هیچ سرور S3 فعالی نیست؛ عکس و فیلم‌ها روی سرور اصلی ذخیره می‌شوند.")
        return super().changelist_view(request, extra_context)

    @admin.action(description="تست اتصال سرورهای انتخاب‌شده")
    def action_test(self, request, queryset):
        for cfg in queryset:
            ok, msg = test_connection(cfg)
            self.message_user(request, f"{cfg.name}: {msg}", messages.SUCCESS if ok else messages.ERROR)

    @admin.action(description="فعال‌کردن (فقط یک سرور انتخاب شود)")
    def action_activate(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "فقط یک سرور را انتخاب کنید.", messages.ERROR)
            return
        cfg = queryset.get()
        if not cfg.last_test_ok:
            self.message_user(request, "ابتدا «تست اتصال» باید موفق باشد.", messages.ERROR)
            return
        cfg.is_active = True
        cfg.save()
        self.message_user(request, f"«{cfg.name}» فعال شد؛ آپلودهای جدید روی آن ذخیره می‌شوند.", messages.SUCCESS)

    @admin.action(description="غیرفعال‌کردن همه (برگشت به سرور اصلی)")
    def action_deactivate_all(self, request, queryset):
        StorageConfig.objects.filter(is_active=True).update(is_active=False)
        self.message_user(request, "همهٔ سرورها غیرفعال شدند؛ آپلودهای جدید روی سرور اصلی ذخیره می‌شوند.", messages.WARNING)
