"""
انتخاب و ساخت backend ذخیره‌سازی.

 storage_for(None)    -> سرور اصلی (FileSystemStorage روی MEDIA_ROOT)
 storage_for(config)  -> S3Storage با تنظیمات همان کانفیگ
"""
from __future__ import annotations

import logging
import uuid

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage
from django.utils import timezone

logger = logging.getLogger(__name__)

_cache: dict[tuple, object] = {}


def get_active_config():
    from .models import StorageConfig

    return StorageConfig.objects.filter(is_active=True).first()


def _local_storage() -> FileSystemStorage:
    # ارزان است و MEDIA_ROOT ممکن است (مثلاً در تست) عوض شود؛ پس کش نمی‌کنیم
    return FileSystemStorage(location=settings.MEDIA_ROOT, base_url=settings.MEDIA_URL)


def build_s3_storage(config):
    try:
        from storages.backends.s3 import S3Storage
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("پکیج django-storages[s3] نصب نیست: pip install -r requirements/base.txt") from exc
    return S3Storage(
        access_key=config.access_key_id,
        secret_key=config.secret_access_key,
        bucket_name=config.bucket_name,
        endpoint_url=config.endpoint_url or None,
        region_name=config.region_name or None,
        location=(config.key_prefix or "").strip("/"),
        custom_domain=config.public_base_url or None,
        querystring_auth=config.signed_urls,
        querystring_expire=config.signed_url_expire_seconds,
        signature_version="s3v4",
        addressing_style=None if config.addressing_style == "auto" else config.addressing_style,
        default_acl=None,
        file_overwrite=False,
    )


def storage_for(config):
    """backend مربوط به یک کانفیگ (None = سرور اصلی). نمونه‌های S3 کش می‌شوند."""
    if config is None:
        return _local_storage()
    key = (config.pk, config.updated_at)
    if key not in _cache:
        _cache[key] = build_s3_storage(config)
    return _cache[key]


def active_label() -> str:
    cfg = get_active_config()
    return f"S3: {cfg.name}" if cfg else "سرور اصلی (محلی)"


def test_connection(config) -> tuple[bool, str]:
    """یک فایل کوچک می‌نویسد، وجودش را چک و حذفش می‌کند و نتیجه را روی کانفیگ ثبت می‌کند."""
    try:
        storage = build_s3_storage(config)
        name = storage.save(f".healthcheck/{uuid.uuid4().hex}.txt", ContentFile(b"ok"))
        try:
            if not storage.exists(name):
                raise RuntimeError("فایل بعد از نوشتن پیدا نشد.")
            storage.url(name)
        finally:
            storage.delete(name)
        ok, msg = True, "اتصال موفق بود (نوشتن، خواندن و حذف)."
    except Exception as exc:  # noqa: BLE001 — هر خطای شبکه/دسترسی را به کاربر نشان بده
        logger.warning("S3 test failed for %s: %s", config.pk, exc)
        ok, msg = False, f"{type(exc).__name__}: {exc}"[:300]
    type(config).objects.filter(pk=config.pk).update(
        last_test_at=timezone.now(), last_test_ok=ok, last_test_message=msg
    )
    config.last_test_ok, config.last_test_message = ok, msg
    return ok, msg
