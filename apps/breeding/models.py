from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

from apps.core.models import TimeStampedModel

GESTATION_DAYS = 63  # میانگین آبستنی سگ (تقریبی؛ حدود ۵۸ تا ۶۸ روز)


class Mating(TimeStampedModel):
    """ثبت یک جفت‌گیری و نتیجهٔ آن؛ مبنای آمار «چند بار جفت خورده و نتیجه چه شد»."""

    class Method(models.TextChoices):
        NATURAL = "natural", "طبیعی"
        ARTIFICIAL = "ai", "تلقیح مصنوعی"

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار نتیجه"
        PREGNANT = "pregnant", "آبستن (تأییدشده)"
        NOT_PREGNANT = "not_pregnant", "آبستن نشد"
        LITTER = "litter", "زایمان انجام شد"
        MISCARRIAGE = "miscarriage", "سقط / از دست رفتن"

    OPEN_STATUSES = ("pending", "pregnant")

    sire = models.ForeignKey("pedigree.Dog", verbose_name="نر", on_delete=models.PROTECT, related_name="matings_as_sire")
    dam = models.ForeignKey("pedigree.Dog", verbose_name="ماده", on_delete=models.PROTECT, related_name="matings_as_dam")
    mated_on = models.DateField("تاریخ جفت‌گیری")
    method = models.CharField("روش", max_length=8, choices=Method.choices, default=Method.NATURAL)
    status = models.CharField("نتیجه", max_length=14, choices=Status.choices, default=Status.PENDING)
    pregnancy_confirmed_on = models.DateField("تاریخ تأیید آبستنی", null=True, blank=True)
    litter = models.OneToOneField(
        "pedigree.Litter", verbose_name="زایمان حاصل", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="mating",
    )
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        verbose_name = "جفت‌گیری"
        verbose_name_plural = "جفت‌گیری‌ها"
        ordering = ["-mated_on", "-id"]
        constraints = [models.CheckConstraint(condition=~Q(sire=F("dam")), name="mating_sire_not_dam")]

    def __str__(self):
        return f"{self.sire} × {self.dam} ({self.mated_on})"

    def get_absolute_url(self):
        return reverse("breeding:mating_detail", args=[self.pk])

    @property
    def expected_due(self):
        return self.mated_on + timedelta(days=GESTATION_DAYS) if self.mated_on else None

    @property
    def is_open(self):
        return self.status in self.OPEN_STATUSES

    def clean(self):
        errors = {}
        if self.sire_id and self.sire.sex != "M":
            errors["sire"] = "نر باید جنسیت نر داشته باشد."
        if self.dam_id and self.dam.sex != "F":
            errors["dam"] = "ماده باید جنسیت ماده داشته باشد."
        if self.sire_id and self.dam_id and self.sire_id == self.dam_id:
            errors["dam"] = "نر و ماده نمی‌توانند یک سگ باشند."
        for field, dog in (("sire", self.sire if self.sire_id else None), ("dam", self.dam if self.dam_id else None)):
            reason = dog.breeding_block_reason(self.mated_on) if dog else None
            if reason:
                errors.setdefault(field, reason)
        for field, dog in (("sire", self.sire if self.sire_id else None), ("dam", self.dam if self.dam_id else None)):
            if dog and dog.birth_date and self.mated_on and self.mated_on <= dog.birth_date:
                errors.setdefault("mated_on", "تاریخ جفت‌گیری قبل از تولد یکی از والدین است.")
        if self.pregnancy_confirmed_on and self.mated_on and self.pregnancy_confirmed_on < self.mated_on:
            errors["pregnancy_confirmed_on"] = "تأیید آبستنی قبل از جفت‌گیری است."
        if self.litter_id and self.sire_id and self.dam_id and (
            self.litter.sire_id != self.sire_id or self.litter.dam_id != self.dam_id
        ):
            errors["litter"] = "پدر و مادر این زایمان با جفت‌گیری یکی نیست."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        if self.litter_id and self.status != self.Status.LITTER:
            self.status = self.Status.LITTER
        super().save(*args, **kwargs)
