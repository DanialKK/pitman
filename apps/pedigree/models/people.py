from datetime import date

from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.db.models import Q

from apps.core.models import TimeStampedModel


class Person(TimeStampedModel):
    """سرپرست / صاحب سگ‌هایی که فروخته یا واگذار شده‌اند."""

    full_name = models.CharField("نام و نام خانوادگی", max_length=150)
    phone = models.CharField("تلفن", max_length=30, blank=True)
    city = models.CharField("شهر", max_length=80, blank=True)
    address = models.TextField("آدرس", blank=True)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        verbose_name = "سرپرست"
        verbose_name_plural = "سرپرست‌ها"
        ordering = ["full_name"]
        indexes = [models.Index(fields=["full_name"])]

    def __str__(self):
        return f"{self.full_name} ({self.phone})" if self.phone else self.full_name


class DogOwnership(TimeStampedModel):
    """
    سابقهٔ فروش / واگذاری / سرپرستی یک سگ. رکوردی که تاریخ پایان ندارد «سرپرست فعلی» است
    (برای هر سگ حداکثر یکی). فروش یا واگذاری فعلی، وضعیت سگ را خودکار «فروخته‌شده» یا
    «واگذارشده» می‌کند.
    """

    class Kind(models.TextChoices):
        SOLD = "sold", "فروش"
        TRANSFERRED = "transferred", "واگذاری (بدون فروش)"
        GUARDIAN = "guardian", "سرپرستی / امانت"

    dog = models.ForeignKey("pedigree.Dog", on_delete=models.CASCADE, related_name="ownerships")
    person = models.ForeignKey("pedigree.Person", verbose_name="سرپرست", on_delete=models.PROTECT, related_name="ownerships")
    kind = models.CharField("نوع", max_length=12, choices=Kind.choices, default=Kind.SOLD)
    from_date = models.DateField("تاریخ شروع")
    to_date = models.DateField("تاریخ پایان (اگر برگشته)", null=True, blank=True)
    price = models.DecimalField("قیمت فروش (تومان)", max_digits=14, decimal_places=0, null=True, blank=True)
    contract_url = models.URLField("لینک قرارداد / مدرک", max_length=1000, blank=True)
    notes = models.TextField("توضیح", blank=True)

    class Meta:
        verbose_name = "سرپرستی"
        verbose_name_plural = "سرپرستی‌ها"
        ordering = ["-from_date", "-id"]
        constraints = [
            models.UniqueConstraint(fields=["dog"], condition=Q(to_date__isnull=True), name="uniq_open_ownership_per_dog"),
        ]

    def __str__(self):
        return f"{self.dog} ← {self.person}"

    @property
    def is_current(self):
        return self.to_date is None

    def clean(self):
        if self.from_date and self.to_date and self.to_date < self.from_date:
            raise ValidationError({"to_date": "تاریخ پایان قبل از شروع است."})
        if self.price is not None and self.kind != self.Kind.SOLD:
            raise ValidationError({"price": "قیمت فقط برای «فروش» ثبت می‌شود."})

    STATUS_FOR_KIND = {"sold": "sold", "transferred": "transferred"}

    def save(self, *args, **kwargs):
        from .dog import Dog

        with transaction.atomic():
            if self.to_date is None:
                # سرپرست فعلی قبلی را ببند
                type(self).objects.filter(dog_id=self.dog_id, to_date__isnull=True).exclude(pk=self.pk).update(
                    to_date=self.from_date or date.today()
                )
            super().save(*args, **kwargs)
            status = self.STATUS_FOR_KIND.get(self.kind)
            if self.to_date is None and status:
                Dog.objects.filter(pk=self.dog_id).update(status=status, for_sale=False, contact_button_enabled=False)
            elif self.to_date is not None:
                self.restore_status_if_returned(self.dog_id)

    @staticmethod
    def restore_status_if_returned(dog_id):
        """اگر دیگر هیچ سرپرست فعالی نیست و سگ «فروخته/واگذارشده» بود، به مجموعه برگردد."""
        from .dog import Dog

        has_open = DogOwnership.objects.filter(dog_id=dog_id, to_date__isnull=True).exclude(
            kind=DogOwnership.Kind.GUARDIAN
        ).exists()
        if not has_open:
            Dog.objects.filter(pk=dog_id, status__in=["sold", "transferred"]).update(status="in_kennel")
