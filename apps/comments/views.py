from django.contrib import messages
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, UpdateView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin

from . import services, spam
from .forms import BlockedKeywordForm, CommentCreateForm, CommentEditForm, CommentFilterForm, PublicCommentForm
from .models import BlockedKeyword, Comment
from .targets import KINDS, get_target, kind_label, kind_of_content_type

THANKS = "ممنون که نظرتان را نوشتید 🙏 نظر شما ثبت شد و بعد از بررسی، در همین صفحه نمایش داده می‌شود."


# ---------------------------------------------------------------- عمومی (بدون ورود)
class CommentSubmitView(View):
    http_method_names = ["post"]

    def post(self, request, kind, pk):
        target = get_target(kind, pk)
        nxt = request.POST.get("next", "").strip()
        if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
            back = nxt.split("#", 1)[0] + "#comment-form"
        else:
            back = target.get_absolute_url() + "#comment-form"
        form = PublicCommentForm(request.POST)
        if not form.is_valid():
            messages.error(request, "نظر ارسال نشد. لطفاً نام و متن نظر را کامل بنویسید و دوباره تلاش کنید.")
            return redirect(back)
        try:
            services.create_public(target, form.cleaned_data, token=form.cleaned_data["token"],
                                   ip=spam.client_ip(request))
        except spam.CommentRejected as exc:
            messages.error(request, str(exc))
            return redirect(back)
        messages.success(request, THANKS)  # حتی برای اسپم، همین پیام: ربات متوجه فیلتر نشود
        return redirect(back)


# ---------------------------------------------------------------- پنل: مدیریت نظرها
class CommentListView(EditorRequiredMixin, ListView):
    template_name = "comments/list.html"
    context_object_name = "items"
    paginate_by = 30

    def get_queryset(self):
        qs = Comment.objects.select_related("content_type", "moderated_by")
        self.kind = self.request.GET.get("kind", "")
        self.status = self.request.GET.get("status", "pending")
        if self.kind in KINDS:
            qs = qs.filter(content_type=services_ct(self.kind))
        if self.status in dict(Comment.Status.choices):
            qs = qs.filter(status=self.status)
        self.filter_form = CommentFilterForm(self.request.GET or None)
        if self.filter_form.is_valid() and self.filter_form.cleaned_data["q"]:
            q = self.filter_form.cleaned_data["q"]
            qs = qs.filter(Q(name__icontains=q) | Q(email__icontains=q) | Q(phone__icontains=q) | Q(body__icontains=q))
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        counts = Comment.objects.values("content_type_id", "status").annotate(n=Count("id"))
        by_kind = {}
        for row in counts:
            kind = kind_of_content_type_id(row["content_type_id"])
            if kind:
                by_kind.setdefault(kind, {}).setdefault(row["status"], 0)
                by_kind[kind][row["status"]] += row["n"]
        status_counts = {s: sum(by_kind.get(k, {}).get(s, 0) for k in KINDS) for s, _ in Comment.Status.choices}
        ctx.update(
            kind=self.kind, status=self.status, filter_form=self.filter_form,
            kind_tabs=[("", "همه", sum(status_counts.values()))] + [
                (k, label, sum(by_kind.get(k, {}).values())) for k, (_, label) in KINDS.items()],
            status_tabs=[(s, label, status_counts[s]) for s, label in Comment.Status.choices],
            kind_label=kind_label, kinds=KINDS,
        )
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


def services_ct(kind):
    from .targets import content_type_for

    return content_type_for(kind)


def kind_of_content_type_id(ct_id):
    from django.contrib.contenttypes.models import ContentType

    ct = ContentType.objects.get_for_id(ct_id)
    return kind_of_content_type(ct)


class CommentActionView(EditorRequiredMixin, View):
    http_method_names = ["post"]

    def post(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        action = request.POST.get("action", "")
        if action == "delete":
            if not request.user.is_panel_admin:
                messages.error(request, "حذف فقط برای مدیر است.")
            else:
                comment.delete()
                messages.success(request, "نظر حذف شد.")
        elif action in ("approve", "reject", "spam", "pending"):
            services.moderate(comment, action, request.user)
            messages.success(request, {"approve": "نظر تأیید شد.", "reject": "نظر رد شد.",
                                       "spam": "به اسپم منتقل شد.", "pending": "به «در انتظار» برگشت."}[action])
        else:
            messages.error(request, "عملیات نامعتبر.")
        nxt = request.POST.get("next", "")
        if nxt and url_has_allowed_host_and_scheme(nxt, allowed_hosts={request.get_host()}):
            return redirect(nxt)
        return redirect("comments:list")


class CommentCreateView(EditorRequiredMixin, CreateView):
    form_class = CommentCreateForm
    template_name = "comments/form.html"
    success_url = reverse_lazy("comments:list")

    def form_valid(self, form):
        from django.contrib.contenttypes.models import ContentType

        from .targets import content_type_for

        target = form.target
        comment = form.save(commit=False)
        comment.content_type = content_type_for(form.cleaned_data["target_kind"])
        comment.object_id = target.pk
        comment.moderated_by = self.request.user
        if comment.status == Comment.Status.APPROVED:
            from django.utils import timezone

            comment.approved_at = timezone.now()
        if comment.admin_reply:
            from django.utils import timezone

            comment.replied_at = timezone.now()
        comment.save()
        messages.success(self.request, "نظر ثبت شد.")
        return redirect(self.success_url)


class CommentUpdateView(EditorRequiredMixin, UpdateView):
    model = Comment
    form_class = CommentEditForm
    template_name = "comments/form.html"
    success_url = reverse_lazy("comments:list")

    def form_valid(self, form):
        from django.utils import timezone

        old_status = Comment.objects.get(pk=self.object.pk).status
        comment = form.save(commit=False)
        comment.moderated_by = self.request.user
        if comment.status == Comment.Status.APPROVED and old_status != Comment.Status.APPROVED:
            comment.approved_at = timezone.now()
        if comment.status != Comment.Status.APPROVED:
            comment.approved_at = None
        if form.cleaned_data["admin_reply"] != Comment.objects.get(pk=comment.pk).admin_reply:
            comment.replied_at = timezone.now() if form.cleaned_data["admin_reply"] else None
        comment.save()
        messages.success(self.request, "تغییرات ذخیره شد.")
        return redirect(self.success_url)

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["target"] = self.object.target
        return ctx


class CommentDeleteView(AdminRequiredMixin, DeleteView):
    model = Comment
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("comments:list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("comments:list")
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "نظر حذف شد.")
        return response


# ---------------------------------------------------------------- کلمات ممنوع
class BlockedListView(AdminRequiredMixin, ListView):
    model = BlockedKeyword
    template_name = "comments/blocked_list.html"
    context_object_name = "words"


class BlockedCreateView(AdminRequiredMixin, CreateView):
    model = BlockedKeyword
    form_class = BlockedKeywordForm
    template_name = "comments/blocked_form.html"
    success_url = reverse_lazy("comments:blocked_list")

    def form_valid(self, form):
        messages.success(self.request, "کلمه اضافه شد.")
        return super().form_valid(form)


class BlockedUpdateView(AdminRequiredMixin, UpdateView):
    model = BlockedKeyword
    form_class = BlockedKeywordForm
    template_name = "comments/blocked_form.html"
    success_url = reverse_lazy("comments:blocked_list")

    def form_valid(self, form):
        messages.success(self.request, "ذخیره شد.")
        return super().form_valid(form)


class BlockedDeleteView(AdminRequiredMixin, DeleteView):
    model = BlockedKeyword
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("comments:blocked_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("comments:blocked_list")
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "کلمه حذف شد.")
        return response
