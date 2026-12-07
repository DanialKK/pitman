from datetime import date

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q
from django.urls import reverse

from apps.core.models import TimeStampedModel
from apps.core.slugs import EnglishSlugField, unique_slug


class DogQuerySet(models.QuerySet):
    def in_kennel(self):
        return self.filter(status=Dog.Status.IN_KENNEL)

    def for_sale(self):
        return self.filter(for_sale=True, status=Dog.Status.IN_KENNEL)

    def ready_breeders(self):
        return self.filter(role=Dog.Role.BREEDER_READY)

    def males(self):
        return self.filter(sex=Dog.Sex.MALE)

    def females(self):
        return self.filter(sex=Dog.Sex.FEMALE)

    def search(self, q: str):
        q = (q or "").strip()
        if not q:
            return self
        return self.filter(
            Q(name__icontains=q)
            | Q(call_name__icontains=q)
            | Q(microchip__icontains=q)
            | Q(registrations__number__icontains=q)
            | Q(ownerships__person__full_name__icontains=q)
        ).distinct()


class Dog(TimeStampedModel):
    class Sex(models.TextChoices):
        MALE = "M", "نر"
        FEMALE = "F", "ماده"

    class Status(models.TextChoices):
        IN_KENNEL = "in_kennel", "در مجموعه"
        SOLD = "sold", "فروخته‌شده"
        TRANSFERRED = "transferred", "واگذارشده"
        RETIRED = "retired", "بازنشسته"
        DECEASED = "deceased", "فوت‌شده"
        EXTERNAL = "external", "خارج از مجموعه (جد / مرجع)"

    class Role(models.TextChoices):
        BREEDER_READY = "breeder_ready", "مولد — آماده جفت‌گیری"
        BREEDER_RESTING = "breeder_resting", "مولد — فعلاً آماده نیست"
        NEUTERED = "neutered", "عقیم‌شده"
        PUPPY_FOR_SALE = "puppy_for_sale", "توله — برای فروش"
        PUPPY_NOT_FOR_SALE = "puppy_not_for_sale", "توله — غیرقابل فروش"

    class NoseColor(models.TextChoices):
        BLACK = "black", "مشکی"
        RED = "red", "قرمز (ردنوز)"
        BLUE = "blue", "آبی / خاکستری (بلونوز)"
        LIVER = "liver", "شکلاتی"
        PINK = "pink", "صورتی"
        BUTTERFLY = "butterfly", "پروانه‌ای (لکه‌دار)"

    class CoatPattern(models.TextChoices):
        SOLID = "solid", "یکدست"
        BRINDLE = "brindle", "ببری"
        PIEBALD = "piebald", "لکه‌دار / سفید همراه"
        TRI = "tri", "سه‌رنگ"
        MERLE = "merle", "مرل"
        OTHER = "other", "سایر"

    class EarType(models.TextChoices):
        NATURAL = "natural", "طبیعی"
        CROPPED = "cropped", "بریده‌شده"

    class TailType(models.TextChoices):
        NATURAL = "natural", "طبیعی"
        DOCKED = "docked", "کوتاه‌شده"

    # --- هویت
    code = models.CharField(
        "کد شناسایی", max_length=8, unique=True, editable=False,
        help_text="کد یکتای عمومی برای استعلام و رهگیری و QR؛ خودکار ساخته می‌شود و تغییر نمی‌کند.",
    )
    slug = EnglishSlugField("اسلاگ", max_length=100, unique=True)
    name = models.CharField("نام رسمی", max_length=150)
    call_name = models.CharField("نام صدا‌زدن", max_length=80, blank=True)
    sex = models.CharField("جنسیت", max_length=1, choices=Sex.choices)
    birth_date = models.DateField("تاریخ تولد", null=True, blank=True)
    death_date = models.DateField("تاریخ فوت", null=True, blank=True)
    status = models.CharField("وضعیت", max_length=12, choices=Status.choices, default=Status.IN_KENNEL)
    role = models.CharField("کاربری (مولد / عقیم / توله)", max_length=20, choices=Role.choices, blank=True)
    role_note = models.CharField("توضیح کاربری", max_length=200, blank=True,
                                 help_text="مثلاً: در دوران شیردهی، منتظر آزمایش لگن، رزرو شده")
    neutered_on = models.DateField("تاریخ عقیم‌سازی", null=True, blank=True)
    for_sale = models.BooleanField(
        "قابل فروش", default=False,
        help_text="برای توله و مولد. «توله — برای فروش» خودکار قابل فروش می‌شود.",
    )
    contact_button_enabled = models.BooleanField(
        "نمایش دکمهٔ تماس در سایت", default=False,
        help_text="فقط برای سگ قابل فروش؛ با فعال‌بودن، بازدیدکننده در سایت می‌تواند برای همین سگ پیام بدهد.",
    )
    microchip = models.CharField("شماره میکروچیپ", max_length=20, unique=True, null=True, blank=True)
    tattoo = models.CharField("خال‌کوبی / پلاک", max_length=40, blank=True)

    # --- نژاد و ظاهر
    breed = models.ForeignKey(
        "pedigree.Breed", verbose_name="نژاد", null=True, blank=True,
        on_delete=models.PROTECT, related_name="dogs",
    )
    variety = models.ForeignKey(
        "pedigree.Variety", verbose_name="زیررده", null=True, blank=True,
        on_delete=models.PROTECT, related_name="dogs",
    )
    mix_description = models.CharField(
        "توضیح میکس", max_length=200, blank=True,
        help_text="مثلاً: پیت‌بول × تریر. فقط برای سگ‌های میکس.",
    )
    bloodline = models.ForeignKey(
        "pedigree.Bloodline", verbose_name="خط خون", null=True, blank=True,
        on_delete=models.PROTECT, related_name="dogs",
    )
    coat_color = models.ForeignKey(
        "pedigree.CoatColor", verbose_name="رنگ مو", null=True, blank=True,
        on_delete=models.PROTECT, related_name="dogs",
    )
    coat_pattern = models.CharField("الگوی مو", max_length=10, choices=CoatPattern.choices, blank=True)
    nose_color = models.CharField("رنگ بینی", max_length=10, choices=NoseColor.choices, blank=True)
    eye_color = models.CharField("رنگ چشم", max_length=40, blank=True)
    markings = models.CharField("خال و نشانه‌ها", max_length=200, blank=True)
    ear_type = models.CharField("گوش", max_length=10, choices=EarType.choices, blank=True)
    tail_type = models.CharField("دم", max_length=10, choices=TailType.choices, blank=True)
    weight_kg = models.DecimalField("وزن فعلی (کیلوگرم)", max_digits=5, decimal_places=1, null=True, blank=True)
    height_cm = models.DecimalField("قد (سانتی‌متر)", max_digits=5, decimal_places=1, null=True, blank=True)

    # --- شجره
    sire = models.ForeignKey(
        "self", verbose_name="پدر", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="sired_dogs",
    )
    dam = models.ForeignKey(
        "self", verbose_name="مادر", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="whelped_dogs",
    )
    litter = models.ForeignKey(
        "pedigree.Litter", verbose_name="زایمان", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="puppies",
    )

    # --- مبدأ (پرورش‌دهنده پیش‌فرض خود مجموعه است). مالک/سرپرست در DogOwnership ثبت می‌شود
    breeder_name = models.CharField(
        "پرورش‌دهنده", max_length=150, blank=True,
        help_text="خالی = خود مجموعه. فقط برای سگ‌های خارجی/وارداتی پر شود.",
    )
    country_of_origin = models.CharField("کشور مبدأ", max_length=60, default="ایران", blank=True)

    notes = models.TextField("یادداشت", blank=True)
    meta_description = models.CharField(
        "توضیح سئو", max_length=200, blank=True,
        help_text="توضیح سئو (۱۴۰ تا ۱۶۰ نویسه). خالی = از نام، جنسیت، نژاد و سن ساخته می‌شود.",
    )
    is_public = models.BooleanField(
        "نمایش عمومی (استعلام و رهگیری)", default=False,
        help_text="اگر فعال باشد، هرکس با کد شناسایی (یا اسکن QR) می‌تواند پروفایل عمومی این سگ را ببیند.",
    )
    created_by = models.ForeignKey(
        "accounts.User", verbose_name="ثبت‌کننده", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+", editable=False,
    )

    objects = DogQuerySet.as_manager()

    class Meta:
        verbose_name = "سگ"
        verbose_name_plural = "سگ‌ها"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["status"]),
            models.Index(fields=["birth_date"]),
        ]
        constraints = [
            models.CheckConstraint(condition=~Q(sire=F("id")), name="dog_sire_not_self"),
            models.CheckConstraint(condition=~Q(dam=F("id")), name="dog_dam_not_self"),
            models.CheckConstraint(condition=~Q(sire=F("dam")), name="dog_sire_not_dam"),
            models.CheckConstraint(
                condition=Q(death_date__isnull=True)
                | Q(birth_date__isnull=True)
                | Q(death_date__gte=F("birth_date")),
                name="dog_death_after_birth",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.call_name})" if self.call_name else self.name

    def get_absolute_url(self):
        return reverse("pedigree:dog_detail", args=[self.pk])

    # ---------------------------------------------------------------- properties
    @property
    def display_name(self):
        return self.call_name or self.name

    @property
    def is_neutered(self):
        return self.role == self.Role.NEUTERED

    @property
    def is_puppy(self):
        return self.role in (self.Role.PUPPY_FOR_SALE, self.Role.PUPPY_NOT_FOR_SALE)

    @property
    def is_for_sale(self):
        return self.for_sale and self.status == self.Status.IN_KENNEL

    @property
    def show_contact_button(self):
        """آیا در سایت برای این سگ دکمهٔ تماس نشان داده شود؟"""
        return self.is_for_sale and self.contact_button_enabled

    @property
    def current_ownership(self):
        """سرپرست فعلی (فروش/واگذاری/سرپرستی بدون تاریخ پایان)؛ از prefetch استفاده می‌کند."""
        for o in self.ownerships.all():
            if o.to_date is None:
                return o
        return None

    @property
    def active_diseases(self):
        return [d for d in self.diseases.all() if d.is_current]

    def breeding_block_reason(self, on_date=None):
        """
        اگر این سگ نباید در جفت‌گیری/زایمان جدید شرکت کند، دلیلش را برمی‌گرداند (وگرنه None).
        سگ عقیم‌شده فقط برای تاریخ‌های قبل از عقیم‌سازی مجاز است.
        """
        if self.role != self.Role.NEUTERED:
            return None
        if self.neutered_on and on_date and on_date <= self.neutered_on:
            return None
        return f"«{self.name}» عقیم‌شده است و نمی‌تواند در جفت‌گیری یا زایمان جدید ثبت شود."

    @property
    def is_external(self):
        return self.status == self.Status.EXTERNAL

    @property
    def breeder_display(self):
        if self.breeder_name:
            return self.breeder_name
        if self.is_external:
            return "نامشخص"
        from apps.core.models import KennelSettings

        return KennelSettings.load().name

    @property
    def age_display(self):
        if not self.birth_date:
            return "—"
        end = self.death_date or date.today()
        months = (end.year - self.birth_date.year) * 12 + (end.month - self.birth_date.month)
        if end.day < self.birth_date.day:
            months -= 1
        months = max(months, 0)
        years, rem = divmod(months, 12)
        if years and rem:
            return f"{years} سال و {rem} ماه"
        if years:
            return f"{years} سال"
        return f"{rem} ماه"

    @property
    def image_alt(self):
        """متن alt عکس‌های سگ: «نام - زیررده یا نژاد» (در صورت وجود)."""
        group = self.variety or self.breed
        return f"{self.name} - {group.name}" if group else self.name

    @property
    def cover_photo(self):
        photos = [m for m in self.media.all() if m.kind == "photo"]
        for m in photos:
            if m.is_cover:
                return m
        return photos[0] if photos else None

    # ---------------------------------------------------------------- validation
    def clean(self):
        errors = {}
        # فروش و دکمهٔ تماس
        if self.role == self.Role.PUPPY_FOR_SALE:
            self.for_sale = True
        elif self.role == self.Role.PUPPY_NOT_FOR_SALE and self.for_sale:
            errors["for_sale"] = "توله‌ی «غیرقابل فروش» نمی‌تواند قابل فروش باشد."
        if self.for_sale and self.status != self.Status.IN_KENNEL:
            errors.setdefault("for_sale", "فقط سگ‌هایی که در مجموعه هستند قابل فروش‌اند.")
        if self.contact_button_enabled and not self.for_sale:
            errors["contact_button_enabled"] = "دکمهٔ تماس فقط برای سگ قابل فروش فعال می‌شود."

        # نژاد اصلی و زیرمجموعه باید هماهنگ باشند
        if self.variety_id:
            if self.breed_id is None:
                self.breed_id = self.variety.breed_id
            elif self.variety.breed_id != self.breed_id:
                errors["variety"] = "این زیررده متعلق به نژاد انتخاب‌شده نیست."

        # لیتر: اگر پدر/مادر خالی است از روی زایمان پر شود؛ اگر پر است باید یکسان باشد
        if self.litter_id:
            litter = self.litter
            if self.sire_id is None:
                self.sire_id = litter.sire_id
            elif self.sire_id != litter.sire_id:
                errors["sire"] = "پدر با پدر ثبت‌شده در زایمان یکی نیست."
            if self.dam_id is None:
                self.dam_id = litter.dam_id
            elif self.dam_id != litter.dam_id:
                errors["dam"] = "مادر با مادر ثبت‌شده در زایمان یکی نیست."
            if self.birth_date is None and litter.birth_date:
                self.birth_date = litter.birth_date

        if self.sire_id and self.sire.sex != self.Sex.MALE:
            errors["sire"] = "پدر باید نر باشد."
        if self.dam_id and self.dam.sex != self.Sex.FEMALE:
            errors["dam"] = "مادر باید ماده باشد."
        if self.sire_id and self.dam_id and self.sire_id == self.dam_id:
            errors["dam"] = "پدر و مادر نمی‌توانند یک سگ باشند."

        if self.birth_date:
            for field, parent in (("sire", self.sire if self.sire_id else None),
                                  ("dam", self.dam if self.dam_id else None)):
                if parent and parent.birth_date and parent.birth_date >= self.birth_date:
                    errors.setdefault(field, "تاریخ تولد والد باید قبل از تاریخ تولد این سگ باشد.")
        if self.birth_date and self.death_date and self.death_date < self.birth_date:
            errors["death_date"] = "تاریخ فوت قبل از تولد است."

        # جلوگیری از چرخه در شجره (سگ جدِ خودش نشود)
        if self.pk and (self.sire_id or self.dam_id) and "sire" not in errors and "dam" not in errors:
            from apps.pedigree.services.tree import would_create_cycle

            if would_create_cycle(self.pk, self.sire_id, self.dam_id):
                errors["sire"] = "این انتخاب باعث چرخه در شجره می‌شود (سگ نمی‌تواند جد خودش باشد)."

        if errors:
            raise ValidationError(errors)

    @property
    def display_code(self):
        """کد برای نمایش و چاپ: XXXX-XXXX"""
        from apps.pedigree.services.codes import format_code

        return format_code(self.code)

    def get_public_url(self):
        return reverse("site:track_detail", args=[self.code])

    def save(self, *args, **kwargs):
        if not self.code:
            from apps.pedigree.services.codes import generate_unique_code

            self.code = generate_unique_code()
        if not self.slug:  # خالی: dog-<code>؛ با تغییر نام عوض نمی‌شود
            self.slug = unique_slug(Dog, f"dog-{self.code.lower()}", exclude_pk=self.pk)
        self.microchip = (self.microchip or "").strip() or None
        # سازگاری داده‌ها حتی وقتی save مستقیم (بدون فرم) صدا زده می‌شود
        if self.role == self.Role.PUPPY_FOR_SALE:
            self.for_sale = True
        elif self.role == self.Role.PUPPY_NOT_FOR_SALE:
            self.for_sale = False
        if self.status != self.Status.IN_KENNEL:
            self.for_sale = False
        if not self.for_sale:
            self.contact_button_enabled = False
        super().save(*args, **kwargs)
