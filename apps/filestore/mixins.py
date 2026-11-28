"""
میکسین فایل ذخیره‌شده روی S3 فعال (یا سرور اصلی) برای مدل‌های جدید.

مدل باید یک FileField (با storage=get_media_storage) داشته باشد و نامش را در
STORED_FIELD بگذارد. این میکسین:
 - هنگام آپلود جدید، سرور فعال را در storage_config ثبت می‌کند (تا با تغییر سرور، لینک قدیمی نشکند)؛
 - فایل قبلی را هنگام جایگزینی/پاک‌کردن حذف می‌کند؛
 - آدرس (stored_url) را از backend درست می‌سازد.
(حذف رکورد → delete_stored_file() را در یک سیگنال post_delete صدا بزنید.)
"""
import logging

from django.db import models

from .services import get_active_config, storage_for

logger = logging.getLogger(__name__)


class StoredFileMixin(models.Model):
    STORED_FIELD = "file"

    storage_config = models.ForeignKey(
        "filestore.StorageConfig", null=True, blank=True, editable=False,
        on_delete=models.PROTECT, related_name="+",
    )

    class Meta:
        abstract = True

    def _stored_file(self):
        return getattr(self, self.STORED_FIELD)

    @property
    def stored_url(self) -> str:
        f = self._stored_file()
        return storage_for(self.storage_config).url(f.name) if f else ""

    def save(self, *args, **kwargs):
        f = self._stored_file()
        if f and not f._committed:
            self.storage_config = get_active_config()
        elif not f:
            self.storage_config = None
        old_name = old_config = None
        if self.pk:
            old = type(self).objects.filter(pk=self.pk).select_related("storage_config").first()
            old_file = getattr(old, self.STORED_FIELD) if old else None
            if old_file:
                old_name, old_config = old_file.name, old.storage_config
        super().save(*args, **kwargs)
        new = self._stored_file()
        if old_name and old_name != (new.name if new else ""):
            self._delete_stored(old_name, old_config)

    def delete_stored_file(self):
        f = self._stored_file()
        if f:
            self._delete_stored(f.name, self.storage_config)

    @staticmethod
    def _delete_stored(name, config):
        try:
            storage_for(config).delete(name)
        except Exception:  # noqa: BLE001 — حذف فایل نباید جلوی کار اصلی را بگیرد
            logger.exception("حذف فایل %s ناموفق بود", name)
