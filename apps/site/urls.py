from django.urls import path

from . import views

app_name = "site"
urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("rules/", views.RulesView.as_view(), name="rules"),
    path("contact/", views.ContactView.as_view(), name="contact"),
    path("track/", views.TrackView.as_view(), name="track"),
    path("track/<str:code>/", views.TrackDetailView.as_view(), name="track_detail"),
    # درخت سگ‌ها و نژادها؛ ترتیب مهم است: our-dogs/dog/<slug>/ باید قبل از our-dogs/<slug>/ بیاید
    # (اسلاگ نژاد «dog» رزرو است). «/dogs/» و «/breeds/» مسیرهای پنل‌اند.
    path("our-dogs/", views.DogListView.as_view(), name="dog_list"),
    path("our-dogs/dog/<str:slug>/", views.DogDetailView.as_view(), name="dog_detail"),
    path("our-dogs/<str:slug>/", views.BreedDetailView.as_view(), name="breed_detail"),
    path("our-dogs/<str:breed_slug>/<str:slug>/", views.VarietyDetailView.as_view(), name="variety_detail"),
    path("articles/", views.BlogListView.as_view(), name="blog_list"),
    path("articles/menu-posts/", views.MenuBlogPostsView.as_view(), name="menu_blog_posts"),
    path("articles/category/<str:slug>/", views.BlogListView.as_view(), name="blog_category"),
    path("articles/<str:slug>/", views.BlogDetailView.as_view(), name="post_detail"),
]
