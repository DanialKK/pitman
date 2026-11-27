from django.contrib.auth.models import AbstractUser
from django.db import models


class Role(models.TextChoices):
    VIEWER = "viewer", "مشاهده‌گر"
    EDITOR = "editor", "ویرایشگر"
    ADMIN = "admin", "مدیر"

    @classmethod
    def at_least(cls, user_role: str, needed: str) -> bool:
        rank = {cls.VIEWER: 0, cls.EDITOR: 1, cls.ADMIN: 2}
        return rank.get(user_role, 0) >= rank.get(needed, 0)


class User(AbstractUser):
    """
    کاربر سفارشی (از همان ابتدا، تا تغییر بعدی مدل کاربر دردسر نشود).
    نقش‌ها: مشاهده‌گر (فقط دیدن) / ویرایشگر (ثبت و ویرایش) / مدیر (حذف، لوکاپ‌ها، تنظیمات).
    """

    role = models.CharField("نقش", max_length=10, choices=Role.choices, default=Role.VIEWER)
    phone = models.CharField("تلفن", max_length=30, blank=True)

    class Meta:
        verbose_name = "کاربر"
        verbose_name_plural = "کاربران"

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = Role.ADMIN
        super().save(*args, **kwargs)

    @property
    def is_editor(self) -> bool:
        return Role.at_least(self.role, Role.EDITOR)

    @property
    def is_panel_admin(self) -> bool:
        return Role.at_least(self.role, Role.ADMIN)
