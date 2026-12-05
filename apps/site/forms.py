from django import forms
from django.core.exceptions import ValidationError

from apps.core.forms import StyledForm


class PublicContactForm(StyledForm):
    """Visitor-facing contact form (with anti-spam honeypot and signed token)."""

    name = forms.CharField(label="نام و نام خانوادگی", max_length=120)
    phone = forms.CharField(label="شماره تماس", max_length=30, required=False)
    email = forms.EmailField(label="ایمیل", required=False)
    subject = forms.CharField(label="موضوع", max_length=150, required=False)
    message = forms.CharField(
        label="پیام",
        widget=forms.Textarea(attrs={"rows": 5}),
    )
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))
    token = forms.CharField(required=False, widget=forms.HiddenInput())

    def clean(self):
        data = super().clean()
        phone = (data.get("phone") or "").strip()
        email = (data.get("email") or "").strip()
        if not phone and not email:
            raise ValidationError("لطفاً حداقل شماره تماس یا ایمیل را وارد کنید.")
        return data
