from django.contrib import admin
from django.urls import path, include
from tasks import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("tasks.urls")),
    path("accounts/register/", views.register_view, name="register"),
    path("accounts/login/", views.login_view, name="login"),
    path("accounts/logout/", views.logout_view, name="logout"),
    path("accounts/telegram/", views.telegram_login_view, name="telegram_login"),
    path("accounts/telegram/link/", views.telegram_link_view, name="telegram_link"),
]
