from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

from apps.core.models import TimeStampedModel


class Litter(TimeStampedModel):
    """یک زایمان؛ برای گروه‌بندی هم‌توله‌ای‌ها."""

    code = models.CharField("کد زایمان", max_length=40, unique=True, help_text="مثلاً L-1404-01")
    sire = models.ForeignKey("pedigree.Dog", verbose_name="پدر", on_delete=models.PROTECT, related_name="litters_sired")
    dam = models.ForeignKey("pedigree.Dog", verbose_name="مادر", on_delete=models.PROTECT, related_name="litters_whelped")
    mating_date = models.DateField("تاریخ جفت‌گیری", null=True, blank=True)
    birth_date = models.DateField("تاریخ زایمان", null=True, blank=True)
    born_alive = models.PositiveSmallIntegerField("زنده‌متولد", null=True, blank=True)
    stillborn = models.PositiveSmallIntegerField("مرده‌متولد", default=0)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        verbose_name = "زایمان"
        verbose_name_plural = "زایمان‌ها"
        ordering = ["-birth_date", "-id"]
        constraints = [
            models.CheckConstraint(condition=~Q(sire=F("dam")), name="litter_sire_not_dam"),
        ]

    def __str__(self):
        return self.code

    def get_absolute_url(self):
        return reverse("pedigree:litter_detail", args=[self.pk])

    def clean(self):
        errors = {}
        if self.sire_id and self.sire.sex != "M":
            errors["sire"] = "پدر باید نر باشد."
        if self.dam_id and self.dam.sex != "F":
            errors["dam"] = "مادر باید ماده باشد."
        if self.mating_date and self.birth_date and self.birth_date < self.mating_date:
            errors["birth_date"] = "تاریخ زایمان قبل از جفت‌گیری است."
        ref_date = self.mating_date or self.birth_date
        for field, parent in (("sire", self.sire if self.sire_id else None), ("dam", self.dam if self.dam_id else None)):
            reason = parent.breeding_block_reason(ref_date) if parent else None
            if reason:
                errors.setdefault(field, reason)
        if errors:
            raise ValidationError(errors)
