from datetime import date

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

from apps.core.models import TimeStampedModel

# مدت آبستنی سگ حدود ۶۳ روز است (معمول ۵۸ تا ۶۸). خارج از ۵۰ تا ۷۵ روز را غیرممکن/اشتباه ثبت می‌گیریم.
GESTATION_MIN_DAYS = 50
GESTATION_MAX_DAYS = 75
GESTATION_USUAL = (58, 68)


class Litter(TimeStampedModel):
    """یک زایمان؛ برای گروه‌بندی هم‌توله‌ای‌ها. با «جفت‌گیری» (apps.breeding) یک‌به‌یک وصل می‌شود."""

    class WhelpMethod(models.TextChoices):
        NATURAL = "natural", "طبیعی"
        ASSISTED = "assisted", "با کمک دامپزشک"
        C_SECTION = "c_section", "سزارین"

    code = models.CharField(
        "کد زایمان", max_length=40, unique=True, blank=True,
        help_text="خالی بگذارید تا خودکار ساخته شود.",
    )
    sire = models.ForeignKey("pedigree.Dog", verbose_name="پدر", on_delete=models.PROTECT, related_name="litters_sired")
    dam = models.ForeignKey("pedigree.Dog", verbose_name="مادر", on_delete=models.PROTECT, related_name="litters_whelped")
    mating_date = models.DateField("تاریخ جفت‌گیری", null=True, blank=True)
    birth_date = models.DateField("تاریخ زایمان", null=True, blank=True)
    born_alive = models.PositiveSmallIntegerField("زنده‌متولد", null=True, blank=True)
    stillborn = models.PositiveSmallIntegerField("مرده‌متولد", default=0)
    males = models.PositiveSmallIntegerField("تعداد نر (از زنده‌ها)", null=True, blank=True)
    females = models.PositiveSmallIntegerField("تعداد ماده (از زنده‌ها)", null=True, blank=True)
    whelp_method = models.CharField("نوع زایمان", max_length=10, choices=WhelpMethod.choices, blank=True)
    complications = models.TextField("عوارض / مشکلات زایمان", blank=True)
    notes = models.TextField("یادداشت", blank=True)

    class Meta:
        verbose_name = "زایمان"
        verbose_name_plural = "زایمان‌ها"
        ordering = ["-birth_date", "-id"]
        constraints = [
            models.CheckConstraint(condition=~Q(sire=F("dam")), name="litter_sire_not_dam"),
        ]

    def __str__(self):
        return self.code or f"زایمان #{self.pk}"

    def get_absolute_url(self):
        return reverse("pedigree:litter_detail", args=[self.pk])

    # ---------------------------------------------------------------- محاسبه‌ها
    @property
    def gestation_days(self):
        """تعداد روز از جفت‌گیری تا زایمان (اگر هر دو تاریخ ثبت شده باشند)."""
        if self.mating_date and self.birth_date:
            return (self.birth_date - self.mating_date).days
        return None

    @property
    def gestation_is_usual(self):
        d = self.gestation_days
        return d is not None and GESTATION_USUAL[0] <= d <= GESTATION_USUAL[1]

    @property
    def total_born(self):
        return (self.born_alive or 0) + (self.stillborn or 0)

    @property
    def registered_puppies(self):
        return len(self.puppies.all())

    @property
    def missing_puppies(self):
        """چند توله‌ی زنده‌متولد هنوز به‌عنوان سگ ثبت نشده است."""
        if self.born_alive is None:
            return None
        return max(self.born_alive - self.registered_puppies, 0)

    # ---------------------------------------------------------------- اعتبارسنجی
    def clean(self):
        errors = {}
        if self.sire_id and self.sire.sex != "M":
            errors["sire"] = "پدر باید نر باشد."
        if self.dam_id and self.dam.sex != "F":
            errors["dam"] = "مادر باید ماده باشد."

        days = self.gestation_days
        if days is not None and not (GESTATION_MIN_DAYS <= days <= GESTATION_MAX_DAYS):
            errors["birth_date"] = (
                f"فاصلهٔ جفت‌گیری تا زایمان {days} روز شده؛ باید بین {GESTATION_MIN_DAYS} تا "
                f"{GESTATION_MAX_DAYS} روز باشد (معمولاً ۵۸ تا ۶۸). تاریخ‌ها را بررسی کنید."
            )

        alive, m, f = self.born_alive, self.males, self.females
        if alive is not None and m is not None and f is not None and m + f != alive:
            errors["females"] = f"تعداد نر + ماده ({m + f}) با زنده‌متولد ({alive}) برابر نیست."
        elif alive is not None and (m or 0) + (f or 0) > alive:
            errors["females"] = "تعداد نر و ماده از زنده‌متولد بیشتر است."

        ref_date = self.mating_date or self.birth_date
        for field, parent in (("sire", self.sire if self.sire_id else None), ("dam", self.dam if self.dam_id else None)):
            reason = parent.breeding_block_reason(ref_date) if parent else None
            if reason:
                errors.setdefault(field, reason)
        if errors:
            raise ValidationError(errors)

    # ---------------------------------------------------------------- کد خودکار
    def _generate_code(self) -> str:
        import jdatetime

        ref = self.birth_date or self.mating_date or date.today()
        year = jdatetime.date.fromgregorian(date=ref).year
        prefix = f"L-{year}-"
        n = type(self).objects.filter(code__startswith=prefix).count() + 1
        while type(self).objects.filter(code=f"{prefix}{n:02d}").exists():
            n += 1
        return f"{prefix}{n:02d}"

    def save(self, *args, **kwargs):
        if not self.code:
            self.code = self._generate_code()
        super().save(*args, **kwargs)
