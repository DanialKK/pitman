from django import forms

INPUT = (
    "block w-full rounded-lg border border-steel-200 bg-white px-3 py-2 text-sm "
    "text-ink-900 placeholder:text-steel-300 focus:border-steel-500 focus:outline-none "
    "focus:ring-2 focus:ring-steel-200"
)
CHECK = "h-4 w-4 rounded border-steel-300 text-steel-700 focus:ring-steel-300"


class StyledFormMixin:
    """کلاس‌های تیلویند را روی همه‌ی ویجت‌ها اعمال می‌کند + date input."""

    def _style_fields(self):
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = CHECK
            elif isinstance(w, forms.CheckboxSelectMultiple):
                w.attrs["class"] = CHECK
            elif isinstance(w, forms.RadioSelect):
                w.attrs["class"] = CHECK
            else:
                base = w.attrs.get("class", "")
                w.attrs["class"] = f"{base} {INPUT}".strip()
            if isinstance(w, forms.Textarea):
                w.attrs.setdefault("rows", 3)
            if isinstance(w, forms.DateInput):
                w.input_type = "date"
                w.format = "%Y-%m-%d"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            if isinstance(field, forms.DateField):
                field.widget = forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"})
        self._style_fields()


class StyledModelForm(StyledFormMixin, forms.ModelForm):
    pass


class StyledForm(StyledFormMixin, forms.Form):
    pass
