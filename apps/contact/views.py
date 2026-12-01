from django.contrib import messages
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import DeleteView, DetailView, ListView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin

from . import services
from .forms import MessageFilterForm, NoteForm
from .models import ContactMessage


class MessageListView(EditorRequiredMixin, ListView):
    template_name = "contact/message_list.html"
    context_object_name = "items"
    paginate_by = 30

    def get_queryset(self):
        self.filter_form = MessageFilterForm(self.request.GET or None)
        qs = ContactMessage.objects.select_related("dog")
        if self.filter_form.is_valid():
            d = self.filter_form.cleaned_data
            if d["q"]:
                q = d["q"]
                qs = qs.filter(Q(name__icontains=q) | Q(phone__icontains=q) | Q(email__icontains=q)
                               | Q(subject__icontains=q) | Q(message__icontains=q))
            if d["status"] == "unread":
                qs = qs.filter(is_read=False)
            elif d["status"] == "open":
                qs = qs.filter(is_handled=False)
            elif d["status"] == "handled":
                qs = qs.filter(is_handled=True)
            if d["source"]:
                qs = qs.filter(source=d["source"])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["filter_form"] = self.filter_form
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        ctx["unread"] = services.unread_count()
        return ctx


class MessageDetailView(EditorRequiredMixin, DetailView):
    template_name = "contact/message_detail.html"
    context_object_name = "item"

    def get_queryset(self):
        return ContactMessage.objects.select_related("dog", "handled_by")

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        if not self.object.is_read:  # با باز کردن، خوانده‌شده می‌شود
            services.mark(self.object, "read", request.user)
        return response

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["note_form"] = NoteForm(initial={"internal_note": self.object.internal_note})
        return ctx


class MessageActionView(EditorRequiredMixin, View):
    """POST: action = read | unread | handled | reopen ؛ note = ذخیرهٔ یادداشت داخلی."""

    ACTIONS = {"read", "unread", "handled", "reopen"}

    def post(self, request, pk):
        item = get_object_or_404(ContactMessage, pk=pk)
        if "note" in request.POST:
            item.internal_note = request.POST.get("internal_note", "").strip()
            item.save(update_fields=["internal_note", "updated_at"])
            messages.success(request, "یادداشت ذخیره شد.")
        else:
            action = request.POST.get("action")
            if action not in self.ACTIONS:
                messages.error(request, "عملیات نامعتبر.")
            else:
                services.mark(item, action, request.user)
                messages.success(request, {
                    "read": "پیام خوانده‌شده شد.", "unread": "پیام به خوانده‌نشده برگشت.",
                    "handled": "پیام پیگیری‌شده شد.", "reopen": "پیام دوباره باز شد.",
                }[action])
        return redirect(item.get_absolute_url())


class MessageDeleteView(AdminRequiredMixin, DeleteView):
    model = ContactMessage
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("contact:message_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("contact:message_detail", args=[self.object.pk])
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "پیام حذف شد.")
        return response
