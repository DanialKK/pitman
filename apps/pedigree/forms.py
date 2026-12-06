from django import forms
from django.core.exceptions import ValidationError
from django.forms import modelform_factory

from apps.core.forms import StyledForm, StyledModelForm

from .models import (
    Breed, Dog, DogDisease, DogMedia, DogOwnership, DogRegistration, DogTitle, HealthRecord,
    Litter, MedicalEvent, Person, TemperamentProfile, TemperamentTest, Variety, WeightLog,
)


class VarietySelect(forms.Select):
    """هر گزینه data-breed دارد تا با JS بر اساس نژاد اصلی فیلتر شود."""

    breed_map: dict = {}

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        key = str(getattr(value, "value", value))
        if key in self.breed_map:
            option["attrs"]["data-breed"] = str(self.breed_map[key])
        return option


class DogForm(StyledModelForm):
    class Meta:
        model = Dog
        exclude = ["created_by"]
        labels = {"is_public": "نمایش در سایت عمومی"}
        help_texts = {"is_public": "با فعال‌بودن، این سگ در سایت عمومی نمایش داده می‌شود."}
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4}), "variety": VarietySelect,
            "meta_description": forms.Textarea(attrs={"rows": 2, "maxlength": 200}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        sires = Dog.objects.males().order_by("name")
        dams = Dog.objects.females().order_by("name")
        if self.instance.pk:
            sires = sires.exclude(pk=self.instance.pk)
            dams = dams.exclude(pk=self.instance.pk)
        self.fields["sire"].queryset = sires
        self.fields["dam"].queryset = dams
        self.fields["breed"].queryset = Breed.objects.filter(is_active=True)
        varieties = Variety.objects.filter(is_active=True).select_related("breed")
        self.fields["variety"].queryset = varieties
        self.fields["variety"].label_from_instance = lambda v: v.name
        self.fields["variety"].widget.breed_map = {str(v.pk): v.breed_id for v in varieties}
        for name in ("bloodline", "coat_color"):
            self.fields[name].queryset = self.fields[name].queryset.filter(is_active=True)
        self.fields["litter"].queryset = Litter.objects.select_related("sire", "dam")


class DogFilterForm(StyledForm):
    q = forms.CharField(label="جستجو", required=False, widget=forms.TextInput(attrs={"placeholder": "نام، میکروچیپ یا شمارهٔ ثبت"}))
    sex = forms.ChoiceField(label="جنسیت", required=False, choices=[("", "همه")] + list(Dog.Sex.choices))
    status = forms.ChoiceField(label="وضعیت", required=False, choices=[("", "همه")] + list(Dog.Status.choices))
    role = forms.ChoiceField(label="کاربری", required=False, choices=[("", "همه")] + list(Dog.Role.choices))
    sale = forms.ChoiceField(label="فروش", required=False, choices=[
        ("", "همه"), ("for_sale", "قابل فروش"), ("contact", "دکمهٔ تماس فعال")])
    breed = forms.ModelChoiceField(label="نژاد", required=False, queryset=Breed.objects.none(), empty_label="همه")
    variety = forms.ModelChoiceField(label="زیررده", required=False, queryset=Variety.objects.none(), empty_label="همه")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["breed"].queryset = Breed.objects.filter(is_active=True)
        self.fields["variety"].queryset = Variety.objects.filter(is_active=True).select_related("breed")
        self.fields["variety"].label_from_instance = lambda v: v.full_label()


class MatingSelect(forms.Select):
    """هر گزینه اطلاعات جفت‌گیری را دارد تا فرم با JS خودکار پر شود."""

    mating_data: dict = {}

    def create_option(self, name, value, label, selected, index, subindex=None, attrs=None):
        option = super().create_option(name, value, label, selected, index, subindex=subindex, attrs=attrs)
        data = self.mating_data.get(str(getattr(value, "value", value)))
        if data:
            option["attrs"].update({"data-sire": data["sire"], "data-dam": data["dam"], "data-date": data["date"]})
        return option


class LitterForm(StyledModelForm):
    """
    ثبت زایمان. اگر «جفت‌گیری مربوط» انتخاب شود، پدر، مادر و تاریخ جفت‌گیری از آن پر می‌شود،
    فاصلهٔ جفت‌گیری تا زایمان بررسی می‌شود و بعد از ذخیره، جفت‌گیری خودکار «زایمان انجام شد» می‌شود.
    """

    mating = forms.ModelChoiceField(
        label="جفت‌گیری مربوط", required=False, queryset=None, widget=MatingSelect,
        help_text="اگر این زایمان از یک جفت‌گیریِ ثبت‌شده است انتخاب کنید؛ مشخصات خودکار پر می‌شود.",
    )

    field_order = ["mating", "code", "sire", "dam", "mating_date", "birth_date", "born_alive", "stillborn",
                   "males", "females", "whelp_method", "complications", "notes"]

    class Meta:
        model = Litter
        fields = ["code", "sire", "dam", "mating_date", "birth_date", "born_alive", "stillborn",
                  "males", "females", "whelp_method", "complications", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3}), "complications": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        from apps.breeding.models import Mating

        super().__init__(*args, **kwargs)
        self.fields["sire"].queryset = Dog.objects.males().order_by("name")
        self.fields["dam"].queryset = Dog.objects.females().order_by("name")
        self.fields["birth_date"].required = True
        self.fields["born_alive"].required = True
        # با انتخاب جفت‌گیری، پدر و مادر از آن پر می‌شود؛ بدون جفت‌گیری در clean() اجباری‌اند
        self.fields["sire"].required = False
        self.fields["dam"].required = False

        qs = Mating.objects.select_related("sire", "dam")
        current = Mating.objects.filter(litter=self.instance).first() if self.instance.pk else None
        qs = qs.filter(litter__isnull=True) | qs.filter(pk=current.pk) if current else qs.filter(litter__isnull=True)
        qs = qs.order_by("-mated_on")
        self.fields["mating"].queryset = qs
        self.fields["mating"].label_from_instance = lambda m: (
            f"{m.sire.display_name} × {m.dam.display_name} — {m.mated_on} ({m.get_status_display()})"
        )
        self.fields["mating"].widget.mating_data = {
            str(m.pk): {"sire": m.sire_id, "dam": m.dam_id, "date": m.mated_on.isoformat()} for m in qs
        }
        if current and "mating" not in self.initial:
            self.initial["mating"] = current.pk

    def clean(self):
        data = super().clean()
        mating = data.get("mating")
        if mating:
            for field in ("sire", "dam"):
                chosen, expected = data.get(field), getattr(mating, field)
                if chosen is None:
                    data[field] = expected
                elif chosen.pk != expected.pk:
                    self.add_error(field, "با والد ثبت‌شده در جفت‌گیری انتخاب‌شده یکی نیست.")
            if not data.get("mating_date"):
                data["mating_date"] = mating.mated_on
            elif data["mating_date"] != mating.mated_on:
                self.add_error("mating_date", f"با تاریخ جفت‌گیریِ ثبت‌شده ({mating.mated_on}) یکی نیست.")
        for field in ("sire", "dam"):
            if not data.get(field) and field not in self.errors:
                self.add_error(field, "این فیلد لازم است.")
        return data

    def save(self, commit=True):
        from apps.breeding.models import Mating

        litter = super().save(commit=commit)
        if commit:
            new = self.cleaned_data.get("mating")
            old = Mating.objects.filter(litter=litter).first()
            if old and old != new:
                old.litter = None
                old.status = Mating.Status.PENDING
                old.save()
            if new:
                new.litter = litter
                new.save()  # وضعیت خودکار «زایمان انجام شد»
        return litter


class PuppyRowForm(StyledForm):
    name = forms.CharField(label="نام", required=False, max_length=150)
    sex = forms.ChoiceField(label="جنسیت", required=False, choices=[("", "—")] + list(Dog.Sex.choices))

    def clean(self):
        data = super().clean()
        if data.get("name") and not data.get("sex"):
            self.add_error("sex", "جنسیت را انتخاب کنید.")
        if data.get("sex") and not data.get("name"):
            self.add_error("name", "نام را وارد کنید.")
        return data


class PuppyCommonForm(StyledForm):
    role = forms.ChoiceField(
        label="کاربری همهٔ توله‌ها", required=False,
        choices=[("", "—")] + [(v, l) for v, l in Dog.Role.choices if v.startswith("puppy")],
        help_text="بعداً برای هر توله جدا قابل تغییر است.",
    )


class _ChildForm(StyledModelForm):
    """فرم‌های وابسته به سگ؛ فیلد dog از URL می‌آید."""

    class Meta:
        exclude = ["dog"]


def child_form(model, form=_ChildForm, **kwargs):
    return modelform_factory(model, form=form, exclude=["dog"], **kwargs)


class _DiseaseBase(_ChildForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["disease"].queryset = self.fields["disease"].queryset.filter(is_active=True)


RegistrationForm = child_form(DogRegistration)
TitleForm = child_form(DogTitle, widgets={"notes": forms.Textarea(attrs={"rows": 2})})
HealthRecordForm = child_form(HealthRecord, widgets={"notes": forms.Textarea(attrs={"rows": 2})})
MedicalEventForm = child_form(MedicalEvent, widgets={"notes": forms.Textarea(attrs={"rows": 2})})
WeightLogForm = child_form(WeightLog)
MediaForm = child_form(DogMedia)
DiseaseForm = child_form(DogDisease, form=_DiseaseBase, widgets={"notes": forms.Textarea(attrs={"rows": 3})})
OwnershipForm = child_form(DogOwnership, widgets={"notes": forms.Textarea(attrs={"rows": 2})})
TemperamentTestForm = child_form(TemperamentTest, widgets={"notes": forms.Textarea(attrs={"rows": 2})})


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleFileField(forms.FileField):
    """چند فایل در یک input (روش رسمی مستندات جنگو)."""

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("widget", MultipleFileInput(attrs={"accept": "image/*,video/*"}))
        super().__init__(*args, **kwargs)

    def clean(self, data, initial=None):
        single = super().clean
        if isinstance(data, (list, tuple)):
            return [single(d, initial) for d in data if d]
        return [single(data, initial)] if data else []


class PersonForm(StyledModelForm):
    class Meta:
        model = Person
        fields = "__all__"
        widgets = {"address": forms.Textarea(attrs={"rows": 2}), "notes": forms.Textarea(attrs={"rows": 3})}


class MediaBulkForm(StyledForm):
    """آپلود چند عکس/فیلم و/یا ثبت چند لینک، یک‌جا."""

    files = MultipleFileField(label="فایل‌ها (عکس و فیلم)", required=False)
    links = forms.CharField(
        label="یا لینک‌ها (هر خط یک لینک)", required=False,
        widget=forms.Textarea(attrs={"rows": 4, "dir": "ltr", "placeholder": "https://..."}),
    )
    caption = forms.CharField(label="توضیح (برای همهٔ موارد)", required=False, max_length=200)
    taken_on = forms.DateField(label="تاریخ", required=False)

    def clean(self):
        data = super().clean()
        url_field = forms.URLField()
        links, errors = [], []
        for line in (data.get("links") or "").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                links.append(url_field.clean(line))
            except ValidationError:
                errors.append(f"لینک نامعتبر: {line}")
        if errors:
            raise ValidationError(errors)
        if not data.get("files") and not links:
            raise ValidationError("حداقل یک فایل یا یک لینک وارد کنید.")
        data["link_list"] = links
        return data


class TemperamentProfileForm(StyledModelForm):
    class Meta:
        model = TemperamentProfile
        exclude = ["dog"]
        widgets = {
            "personality_tags": forms.CheckboxSelectMultiple,
            "interests": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["personality_tags"].queryset = self.fields["personality_tags"].queryset.filter(is_active=True)
        self.fields["interests"].queryset = self.fields["interests"].queryset.filter(is_active=True)
        for f in TemperamentProfile.RATING_FIELDS:
            self.fields[f].empty_label = "—"

