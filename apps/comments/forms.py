from django import forms
from django.core.exceptions import ValidationError

from apps.core.forms import StyledForm, StyledModelForm

from . import spam
from .models import BlockedKeyword, Comment
from .targets import KINDS


class PublicCommentForm(StyledForm):
    name = forms.CharField(label="نام", min_length=2, max_length=80)
    email = forms.EmailField(label="ایمیل (اختیاری)", required=False, max_length=254)
    phone = forms.CharField(label="تلفن (اختیاری)", required=False, max_length=20,
                            widget=forms.TextInput(attrs={"dir": "ltr", "inputmode": "tel"}))
    body = forms.CharField(label="متن نظر", min_length=5, max_length=2000, widget=forms.Textarea(attrs={"rows": 4}))
    # فیلد مخفی برای تله‌ی رباتی؛ انسان‌ها نمی‌بینند
    website = forms.CharField(required=False, label="", widget=forms.TextInput(attrs={
        "tabindex": "-1", "autocomplete": "off", "aria-hidden": "true"}))
    token = forms.CharField(widget=forms.HiddenInput)

    def clean_phone(self):
        raw = self.cleaned_data.get("phone", "")
        if not raw:
            return ""
        phone = spam.normalize_phone(raw)
        digits = phone.lstrip("+")
        if not (9 <= len(digits) <= 15):
            raise ValidationError("شماره تلفن درست نیست (مثلاً 09121234567).")
        return phone

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if len(body) < 5:
            raise ValidationError("متن نظر کوتاه است.")
        return body


class CommentEditForm(StyledModelForm):
    class Meta:
        model = Comment
        fields = ["name", "email", "phone", "body", "status", "admin_reply"]
        widgets = {"body": forms.Textarea(attrs={"rows": 5}), "admin_reply": forms.Textarea(attrs={"rows": 4})}

    def clean_phone(self):
        raw = self.cleaned_data.get("phone", "")
        return spam.normalize_phone(raw) if raw else ""


class CommentCreateForm(CommentEditForm):
    """ثبت دستی نظر توسط مدیر/ویرایشگر (مثلاً از تماس تلفنی)."""

    target_kind = forms.ChoiceField(label="مربوط به", choices=[(k, label) for k, (_, label) in KINDS.items()])
    target_id = forms.IntegerField(label="شناسهٔ سگ یا نوشته", min_value=1)

    class Meta(CommentEditForm.Meta):
        fields = ["target_kind", "target_id", "name", "email", "phone", "body", "status", "admin_reply"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["status"].initial = Comment.Status.APPROVED

    def clean(self):
        data = super().clean()
        kind, pk = data.get("target_kind"), data.get("target_id")
        if kind and pk:
            from .targets import get_target
            from django.http import Http404

            try:
                self.target = get_target(kind, pk)
            except Http404:
                raise ValidationError({"target_id": "موردی با این شناسه پیدا نشد."})
        return data


class BlockedKeywordForm(StyledModelForm):
    class Meta:
        model = BlockedKeyword
        fields = ["word", "is_active"]

    def clean_word(self):
        word = " ".join(self.cleaned_data["word"].split()).strip()
        if len(word) < 2:
            raise ValidationError("کلمه کوتاه است.")
        if BlockedKeyword.objects.filter(word__iexact=word).exclude(pk=self.instance.pk or 0).exists():
            raise ValidationError("این کلمه قبلاً اضافه شده است.")
        return word


class CommentFilterForm(StyledForm):
    q = forms.CharField(label="جستجو", required=False,
                        widget=forms.TextInput(attrs={"placeholder": "نام، ایمیل، تلفن یا متن"}))
