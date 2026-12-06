from django.urls import path

from . import views

app_name = "site"
urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("rules/", views.RulesView.as_view(), name="rules"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    # آدرس‌های قدیمیِ عددی (۳۰۱ به اسلاگ) باید قبل از مسیرهای اسلاگی بیایند
    path("breeds/<int:pk>/", views.LegacyBreedRedirectView.as_view(), name="breed_detail_legacy"),
    path("breeds/<int:breed_pk>/varieties/<int:pk>/", views.LegacyVarietyRedirectView.as_view(), name="variety_detail_legacy"),
    path("breeds/<str:slug>/", views.BreedDetailView.as_view(), name="breed_detail"),
    path("breeds/<str:breed_slug>/<str:slug>/", views.VarietyDetailView.as_view(), name="variety_detail"),
    path("track/", views.TrackView.as_view(), name="track"),
    path("track/<str:code>/", views.TrackDetailView.as_view(), name="track_detail"),
    path("dog/<int:pk>/", views.LegacyDogRedirectView.as_view(), name="dog_detail_legacy"),
    path("dog/<str:slug>/", views.DogDetailView.as_view(), name="dog_detail"),
    path("our-dogs/", views.DogListView.as_view(), name="dog_list"),  # «/dogs/» مسیر پنل است؛ صفحهٔ عمومی جدا
    path("articles/", views.BlogListView.as_view(), name="blog_list"),
    path("articles/menu-posts/", views.MenuBlogPostsView.as_view(), name="menu_blog_posts"),
    path("articles/category/<str:slug>/", views.BlogListView.as_view(), name="blog_category"),
    path("articles/<str:slug>/", views.BlogDetailView.as_view(), name="post_detail"),
]
