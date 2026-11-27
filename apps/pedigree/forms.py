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
        exclude = ["created_by", "is_public"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 4}), "variety": VarietySelect}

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
    breed = forms.ModelChoiceField(label="نژاد", required=False, queryset=Breed.objects.none(), empty_label="همه")
    variety = forms.ModelChoiceField(label="زیررده", required=False, queryset=Variety.objects.none(), empty_label="همه")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["breed"].queryset = Breed.objects.filter(is_active=True)
        self.fields["variety"].queryset = Variety.objects.filter(is_active=True).select_related("breed")
        self.fields["variety"].label_from_instance = lambda v: v.full_label()


class LitterForm(StyledModelForm):
    class Meta:
        model = Litter
        fields = "__all__"
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sire"].queryset = Dog.objects.males().order_by("name")
        self.fields["dam"].queryset = Dog.objects.females().order_by("name")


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

