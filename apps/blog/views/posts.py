from django.contrib import messages
from django.db.models import Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views import View
from django.views.generic import CreateView, DetailView, ListView, TemplateView, UpdateView

from apps.accounts.models import Role
from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin, RoleRequiredMixin

from .. import services
from ..forms import PostFilterForm, PostForm
from ..models import Post, PostRevision

TABS = [
    ("", "همه"), ("published", "منتشرشده"), ("scheduled", "زمان‌بندی‌شده"),
    ("draft", "پیش‌نویس"), ("trashed", "زباله‌دان"),
]


class PostListView(RoleRequiredMixin, ListView):
    template_name = "blog/post_list.html"
    context_object_name = "posts"
    paginate_by = 20

    def _base(self):
        qs = Post.objects.select_related("author", "cover", "cover__storage_config").prefetch_related("categories")
        if not self.request.user.is_editor:
            qs = qs.live()  # بیننده فقط نوشته‌های منتشرشده را می‌بیند
        return qs

    def get_queryset(self):
        qs = self._base()
        self.tab = self.request.GET.get("status", "")
        if self.tab == "published":
            qs = qs.live()
        elif self.tab == "scheduled":
            qs = qs.scheduled()
        elif self.tab == "draft":
            qs = qs.drafts()
        elif self.tab == "trashed":
            qs = qs.trashed()
        else:
            self.tab = ""
            qs = qs.not_trashed()
        self.filter_form = PostFilterForm(self.request.GET or None)
        if self.filter_form.is_valid():
            d = self.filter_form.cleaned_data
            qs = qs.search(d["q"])
            if d["category"]:
                qs = qs.in_category(d["category"])
            if d["tag"]:
                qs = qs.filter(tags=d["tag"])
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        now = timezone.now()
        c = Post.objects.aggregate(
            all=Count("id", filter=~Q(status=Post.Status.TRASHED)),
            published=Count("id", filter=Q(status=Post.Status.PUBLISHED, published_at__lte=now)),
            scheduled=Count("id", filter=Q(status=Post.Status.PUBLISHED, published_at__gt=now)),
            draft=Count("id", filter=Q(status=Post.Status.DRAFT)),
            trashed=Count("id", filter=Q(status=Post.Status.TRASHED)),
        )
        ctx["tabs"] = [(key, label, c["all" if key == "" else key]) for key, label in TABS]
        ctx["tab"] = self.tab
        ctx["filter_form"] = self.filter_form
        params = self.request.GET.copy()
        params.pop("page", None)
        ctx["querystring"] = params.urlencode()
        return ctx


class PostDetailView(RoleRequiredMixin, DetailView):
    """پیش‌نمایش نوشته (برای ویرایشگر شامل پیش‌نویس هم می‌شود)."""

    template_name = "blog/post_detail.html"
    context_object_name = "post"

    def get_queryset(self):
        qs = Post.objects.select_related("author", "cover", "cover__storage_config").prefetch_related("categories", "tags")
        return qs if self.request.user.is_editor else qs.live()


class _PostFormMixin(EditorRequiredMixin):
    model = Post
    form_class = PostForm
    template_name = "blog/post_form.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["api"] = {
            "upload": reverse("blog:api_media_upload"), "browse": reverse("blog:api_media_browse"),
            "embed": reverse("blog:api_embed"), "category": reverse("blog:api_category"),
        }
        ctx["cover_obj"] = self.object.cover if getattr(self, "object", None) and self.object.pk else None
        return ctx


class PostCreateView(_PostFormMixin, CreateView):
    def form_valid(self, form):
        form.instance.author = self.request.user
        form.instance.last_edited_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "نوشته ذخیره شد.")
        return response

    def get_success_url(self):
        return reverse("blog:post_update", args=[self.object.pk])


class PostUpdateView(_PostFormMixin, UpdateView):
    def dispatch(self, request, *args, **kwargs):
        response = super().dispatch(request, *args, **kwargs)
        return response

    def get(self, request, *args, **kwargs):
        post = self.get_object()
        if post.status == Post.Status.TRASHED:
            messages.error(request, "این نوشته در زباله‌دان است؛ اول آن را بازگردانی کنید.")
            return redirect(reverse("blog:post_list") + "?status=trashed")
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        if self.get_object().status == Post.Status.TRASHED:
            raise Http404
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        form.instance.last_edited_by = self.request.user
        response = super().form_valid(form)
        messages.success(self.request, "تغییرات ذخیره شد.")
        return response

    def get_success_url(self):
        return reverse("blog:post_update", args=[self.object.pk])


class PostTrashView(EditorRequiredMixin, View):
    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        services.trash(post, request.user)
        messages.success(request, "نوشته به زباله‌دان رفت.")
        return redirect("blog:post_list")


class PostRestoreView(EditorRequiredMixin, View):
    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk, status=Post.Status.TRASHED)
        services.restore_from_trash(post, request.user)
        messages.success(request, "نوشته بازگردانی شد (به‌صورت پیش‌نویس).")
        return redirect("blog:post_update", pk=post.pk)


class PostDeleteView(AdminRequiredMixin, View):
    """حذف همیشگی؛ فقط برای نوشته‌ی داخل زباله‌دان."""

    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk, status=Post.Status.TRASHED)
        post.delete()
        messages.success(request, "نوشته برای همیشه حذف شد.")
        return redirect(reverse("blog:post_list") + "?status=trashed")


class PostEmptyTrashView(AdminRequiredMixin, View):
    def post(self, request):
        n, _ = Post.objects.trashed().delete()
        messages.success(request, "زباله‌دان خالی شد." if n else "زباله‌دان خالی است.")
        return redirect(reverse("blog:post_list") + "?status=trashed")


class PostBulkView(EditorRequiredMixin, View):
    """عملیات گروهی روی نوشته‌های انتخاب‌شده در فهرست."""

    ACTIONS = {"trash", "publish", "draft", "restore", "feature", "unfeature", "delete"}

    def post(self, request):
        action = request.POST.get("action")
        ids = [int(i) for i in request.POST.getlist("ids") if i.isdigit()]
        back = request.POST.get("next") or reverse("blog:post_list")
        if action not in self.ACTIONS or not ids:
            messages.error(request, "یک عملیات و حداقل یک نوشته را انتخاب کنید.")
            return redirect(back)
        if action == "delete" and not Role.at_least(request.user.role, Role.ADMIN):
            messages.error(request, "حذف همیشگی فقط برای مدیر است.")
            return redirect(back)
        posts = list(Post.objects.filter(pk__in=ids))
        done = 0
        for post in posts:
            if action == "trash" and post.status != Post.Status.TRASHED:
                services.trash(post, request.user)
            elif action == "restore" and post.status == Post.Status.TRASHED:
                services.restore_from_trash(post, request.user)
            elif action == "delete" and post.status == Post.Status.TRASHED:
                post.delete()
            elif action in ("publish", "draft", "feature", "unfeature") and post.status != Post.Status.TRASHED:
                post.last_edited_by = request.user
                if action == "publish":
                    post.status = Post.Status.PUBLISHED
                elif action == "draft":
                    post.status = Post.Status.DRAFT
                else:
                    post.is_featured = action == "feature"
                post.save()
            else:
                continue
            done += 1
        messages.success(request, f"عملیات روی {done} نوشته انجام شد.")
        return redirect(back if back.startswith("/") else reverse("blog:post_list"))


class PostRevisionsView(EditorRequiredMixin, TemplateView):
    template_name = "blog/post_revisions.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        post = get_object_or_404(Post, pk=self.kwargs["pk"])
        ctx.update(post=post, revisions=post.revisions.select_related("created_by"))
        return ctx


class PostRevisionRestoreView(EditorRequiredMixin, View):
    def post(self, request, pk, rev_pk):
        post = get_object_or_404(Post, pk=pk)
        revision = get_object_or_404(PostRevision, pk=rev_pk, post=post)
        if post.status == Post.Status.TRASHED:
            messages.error(request, "نوشتهٔ داخل زباله‌دان را نمی‌شود برگرداند.")
            return redirect("blog:post_revisions", pk=pk)
        services.restore_revision(post, revision, request.user)
        messages.success(request, "نسخه بازگردانی شد (نسخهٔ قبلی هم نگه داشته می‌شود).")
        return redirect("blog:post_update", pk=pk)
