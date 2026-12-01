from django.contrib import messages
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse, reverse_lazy
from django.views import View
from django.views.generic import CreateView, DeleteView, ListView, TemplateView, UpdateView

from apps.core.mixins import AdminRequiredMixin, EditorRequiredMixin, SuccessMessageMixin

from .. import services
from ..forms import CategoryForm, TagForm
from ..models import Category, Tag


def _tree(categories):
    """[(category, depth)] به ترتیب درختی."""
    by_parent: dict = {}
    for c in categories:
        by_parent.setdefault(c.parent_id, []).append(c)
    out = []

    def walk(parent_id, depth):
        for c in by_parent.get(parent_id, []):
            out.append((c, depth))
            walk(c.pk, depth + 1)

    walk(None, 0)
    return out


class CategoryListView(EditorRequiredMixin, TemplateView):
    template_name = "blog/category_list.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cats = list(Category.objects.annotate(post_count=Count("posts", distinct=True)))
        ctx["tree"] = _tree(cats)
        return ctx


class CategoryCreateView(EditorRequiredMixin, SuccessMessageMixin, CreateView):
    model, form_class = Category, CategoryForm
    template_name = "blog/category_form.html"
    success_url = reverse_lazy("blog:category_list")
    success_message = "دسته‌بندی اضافه شد."


class CategoryUpdateView(EditorRequiredMixin, SuccessMessageMixin, UpdateView):
    model, form_class = Category, CategoryForm
    template_name = "blog/category_form.html"
    success_url = reverse_lazy("blog:category_list")
    success_message = "دسته‌بندی ذخیره شد."


class CategoryDeleteView(AdminRequiredMixin, TemplateView):
    template_name = "blog/category_delete.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        cat = get_object_or_404(Category, pk=self.kwargs["pk"])
        ctx.update(category=cat, post_count=cat.posts.count())
        return ctx

    def post(self, request, pk):
        cat = get_object_or_404(Category, pk=pk)
        if cat.is_default:
            messages.error(request, "دستهٔ پیش‌فرض حذف نمی‌شود.")
            return redirect("blog:category_list")
        moved = services.reassign_and_delete_category(cat)
        messages.success(request, "دسته حذف شد." + (f" {moved} نوشته به «بدون دسته‌بندی» رفت." if moved else ""))
        return redirect("blog:category_list")


class TagListView(EditorRequiredMixin, ListView):
    template_name = "blog/tag_list.html"
    context_object_name = "tags"
    paginate_by = 50

    def get_queryset(self):
        qs = Tag.objects.annotate(post_count=Count("posts", distinct=True))
        q = (self.request.GET.get("q") or "").strip()
        return qs.filter(name__icontains=q) if q else qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["q"] = self.request.GET.get("q", "")
        ctx["querystring"] = f"q={ctx['q']}" if ctx["q"] else ""
        return ctx


class TagCreateView(EditorRequiredMixin, SuccessMessageMixin, CreateView):
    model, form_class = Tag, TagForm
    template_name = "blog/tag_form.html"
    success_url = reverse_lazy("blog:tag_list")
    success_message = "برچسب اضافه شد."


class TagUpdateView(EditorRequiredMixin, SuccessMessageMixin, UpdateView):
    model, form_class = Tag, TagForm
    template_name = "blog/tag_form.html"
    success_url = reverse_lazy("blog:tag_list")
    success_message = "برچسب ذخیره شد."


class TagDeleteView(AdminRequiredMixin, DeleteView):
    model = Tag
    template_name = "pedigree/confirm_delete.html"
    success_url = reverse_lazy("blog:tag_list")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["cancel_url"] = reverse("blog:tag_list")
        return ctx

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, "برچسب حذف شد.")
        return response
