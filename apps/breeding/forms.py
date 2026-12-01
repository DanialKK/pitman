from django import forms

from apps.core.forms import StyledForm, StyledModelForm
from apps.pedigree.models import Dog, Litter

from .models import Mating


class MatingForm(StyledModelForm):
    class Meta:
        model = Mating
        fields = ["sire", "dam", "mated_on", "gestation_days", "method", "status", "pregnancy_confirmed_on", "litter", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sire"].queryset = Dog.objects.males().exclude(role=Dog.Role.NEUTERED).order_by("name")
        self.fields["dam"].queryset = Dog.objects.females().exclude(role=Dog.Role.NEUTERED).order_by("name")
        pair = {}
        if self.instance.pk:
            pair = {"sire_id": self.instance.sire_id, "dam_id": self.instance.dam_id}
        self.fields["litter"].queryset = Litter.objects.filter(**pair) if pair else Litter.objects.none()
        self.fields["litter"].help_text = "معمولاً لازم نیست؛ زایمان را از دکمهٔ «ثبت زایمان» در صفحهٔ جفت‌گیری ثبت کنید تا خودکار وصل شود."
        # «زایمان انجام شد» فقط با وصل‌شدن یک زایمان ثبت می‌شود
        if not self.instance.litter_id:
            self.fields["status"].choices = [c for c in self.fields["status"].choices if c[0] != Mating.Status.LITTER]


class MatingFilterForm(StyledForm):
    q = forms.CharField(label="جستجو (نام سگ)", required=False)
    status = forms.ChoiceField(label="نتیجه", required=False, choices=[("", "همه")] + list(Mating.Status.choices))


class MatingCheckForm(StyledForm):
    sire = forms.ModelChoiceField(label="نر", queryset=Dog.objects.none())
    dam = forms.ModelChoiceField(label="ماده", queryset=Dog.objects.none())
    on_date = forms.DateField(label="تاریخ جفت‌گیری (اختیاری)", required=False)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["sire"].queryset = Dog.objects.males().order_by("name")
        self.fields["dam"].queryset = Dog.objects.females().order_by("name")

    def clean(self):
        data = super().clean()
        if data.get("sire") and data.get("dam") and data["sire"].pk == data["dam"].pk:
            raise forms.ValidationError("نر و ماده نمی‌توانند یک سگ باشند.")
        return data
