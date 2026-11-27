from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible

from .services import get_active_config, storage_for


@deconstructible
class ConfigurableStorage(Storage):
    """
    Storage پویا: هر بار که فایل جدیدی ذخیره می‌شود، سرور S3 «فعال» (یا سرور اصلی
    در نبود کانفیگ فعال) را انتخاب می‌کند.

    خواندن/حذف فایل‌های قدیمی از طریق این کلاس انجام نمی‌شود؛ مدل DogMedia با
    `storage_config` می‌داند هر فایل روی کدام backend است.
    """

    def _backend(self):
        return storage_for(get_active_config())

    def save(self, name, content, max_length=None):
        return self._backend().save(name, content, max_length=max_length)

    def _open(self, name, mode="rb"):
        return self._backend()._open(name, mode)

    def delete(self, name):
        return self._backend().delete(name)

    def exists(self, name):
        return self._backend().exists(name)

    def url(self, name):
        return self._backend().url(name)

    def size(self, name):
        return self._backend().size(name)

    def listdir(self, path):
        return self._backend().listdir(path)

    def get_available_name(self, name, max_length=None):
        return self._backend().get_available_name(name, max_length=max_length)


_instance = ConfigurableStorage()


def get_media_storage():
    """callable برای FileField(storage=...) — در migration به همین نام ارجاع می‌شود."""
    return _instance
