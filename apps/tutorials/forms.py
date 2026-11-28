from django import forms

from apps.core.forms import StyledModelForm

from .models import Tutorial


class TutorialForm(StyledModelForm):
    class Meta:
        model = Tutorial
        fields = ["title", "description", "video_file", "video_url", "thumbnail_url", "published_on", "is_published"]
        widgets = {"description": forms.Textarea(attrs={"rows": 8})}
