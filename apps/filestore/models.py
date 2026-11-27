from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q

from apps.core.models import TimeStampedModel

# اگر هرکدام از این فیلدها عوض شود، نتیجهٔ «تست اتصال» قبلی بی‌اعتبار می‌شود
CONNECTION_FIELDS = (
    "endpoint_url", "region_name", "bucket_name", "access_key_id",
    "secret_access_key", "key_prefix", "addressing_style",
)


class StorageConfig(TimeStampedModel):
    """
    یک سرور S3 (یا سازگار با S3 مثل MinIO، آروان‌کلاد، لیارا ...).

    - اگر هیچ کانفیگی «فعال» نباشد، فایل‌ها روی سرور اصلی (MEDIA_ROOT) ذخیره می‌شوند (حالت توسعه).
    - فقط یک کانفیگ می‌تواند فعال باشد.
    - هر فایل آپلودشده به کانفیگی که روی آن ذخیره شده وصل می‌ماند؛ پس تغییر کانفیگ فعال
      فایل‌های قبلی را خراب نمی‌کند (فقط آپلودهای جدید به کانفیگ جدید می‌روند).
    """

    class Addressing(models.TextChoices):
        AUTO = "auto", "خودکار"
        PATH = "path", "Path-style (MinIO و بیشتر سرویس‌های داخلی)"
        VIRTUAL = "virtual", "Virtual-host (AWS)"

    name = models.CharField("نام", max_length=100, unique=True)
    endpoint_url = models.URLField(
        "Endpoint", blank=True,
        help_text="برای AWS خالی بگذارید. برای MinIO/آروان/لیارا آدرس سرویس، مثلاً https://s3.example.com",
    )
    region_name = models.CharField("Region", max_length=60, blank=True, help_text="مثلاً us-east-1 یا ir-thr-at1")
    bucket_name = models.CharField("نام Bucket", max_length=120)
    access_key_id = models.CharField("Access Key", max_length=200)
    secret_access_key = models.CharField("Secret Key", max_length=300)
    key_prefix = models.CharField("پوشهٔ پایه", max_length=100, blank=True, default="pitman/",
                                  help_text="همهٔ فایل‌ها زیر این مسیر ذخیره می‌شوند؛ مثلاً pitman/")
    public_base_url = models.CharField(
        "دامنهٔ عمومی / CDN", max_length=200, blank=True,
        help_text="اختیاری. فقط دامنه، مثلاً cdn.example.com (بدون https://). خالی = آدرس خود باکت.",
    )
    signed_urls = models.BooleanField(
        "لینک امضاشده (باکت خصوصی)", default=False,
        help_text="اگر باکت خصوصی است فعال کنید؛ لینک‌ها موقتی می‌شوند.",
    )
    signed_url_expire_seconds = models.PositiveIntegerField("اعتبار لینک امضاشده (ثانیه)", default=3600)
    addressing_style = models.CharField("نوع آدرس‌دهی", max_length=8, choices=Addressing.choices, default=Addressing.AUTO)

    is_active = models.BooleanField(
        "فعال", default=False,
        help_text="فقط یک سرور می‌تواند فعال باشد. بدون سرور فعال، فایل‌ها روی سرور اصلی ذخیره می‌شوند.",
    )

    last_test_at = models.DateTimeField("آخرین تست اتصال", null=True, blank=True, editable=False)
    last_test_ok = models.BooleanField("نتیجهٔ تست", null=True, blank=True, editable=False)
    last_test_message = models.CharField("پیام تست", max_length=300, blank=True, editable=False)

    class Meta:
        verbose_name = "سرور S3"
        verbose_name_plural = "سرورهای S3"
        ordering = ["-is_active", "name"]
        constraints = [
            models.UniqueConstraint(fields=["is_active"], condition=Q(is_active=True), name="uniq_active_storage"),
        ]

    def __str__(self):
        return f"{self.name}{' (فعال)' if self.is_active else ''}"

    @classmethod
    def from_db(cls, db, field_names, values):
        obj = super().from_db(db, field_names, values)
        obj._loaded = {f: getattr(obj, f) for f in CONNECTION_FIELDS if f in field_names}
        return obj

    def clean(self):
        self.public_base_url = (self.public_base_url or "").replace("https://", "").replace("http://", "").strip("/ ")
        if self.key_prefix and not self.key_prefix.endswith("/"):
            self.key_prefix += "/"
        if self.is_active:
            if self._connection_changed() or not self.last_test_ok:
                raise ValidationError(
                    "برای فعال‌سازی، ابتدا باید «تست اتصال» موفق باشد: سرور را غیرفعال ذخیره کنید، "
                    "در لیست گزینهٔ «تست اتصال» را بزنید و بعد فعالش کنید."
                )

    def _connection_changed(self) -> bool:
        loaded = getattr(self, "_loaded", None)
        if loaded is None:  # رکورد جدید
            return True
        return any(getattr(self, f) != loaded.get(f) for f in CONNECTION_FIELDS)

    def save(self, *args, **kwargs):
        with transaction.atomic():
            if self.pk and self._connection_changed():
                # تغییر اتصال = نتیجهٔ تست قبلی بی‌اعتبار؛ باید دوباره تست و فعال شود
                self.last_test_ok = None
                self.last_test_message = ""
                self.last_test_at = None
                self.is_active = False
            if self.is_active:
                StorageConfig.objects.filter(is_active=True).exclude(pk=self.pk).update(is_active=False)
            super().save(*args, **kwargs)
            self._loaded = {f: getattr(self, f) for f in CONNECTION_FIELDS}
