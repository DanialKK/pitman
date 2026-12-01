from django import forms

from apps.core.forms import StyledForm


class MessageFilterForm(StyledForm):
    q = forms.CharField(label="جستجو", required=False, widget=forms.TextInput(attrs={"placeholder": "نام، تلفن، ایمیل یا متن"}))
    status = forms.ChoiceField(
        label="وضعیت", required=False,
        choices=[("", "همه"), ("unread", "خوانده‌نشده"), ("open", "پیگیری‌نشده"), ("handled", "پیگیری‌شده")],
    )
    source = forms.ChoiceField(label="منبع", required=False, choices=[])

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import ContactMessage

        self.fields["source"].choices = [("", "همه")] + list(ContactMessage.Source.choices)


class NoteForm(StyledForm):
    internal_note = forms.CharField(label="یادداشت داخلی", required=False, widget=forms.Textarea(attrs={"rows": 3}))
