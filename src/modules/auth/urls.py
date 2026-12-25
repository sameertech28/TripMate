"""URL routing for auth SSR pages and JSON APIs."""

from django.urls import path

from modules.auth import views

app_name = "auth"

urlpatterns = [
    path("register/", views.register_page, name="register"),
    path("login/", views.login_page, name="login"),
    path("logout/", views.logout_page, name="logout"),
    path("forgot-password/", views.forgot_password_page, name="forgot_password"),
    path("reset-password/<str:uid>/<str:token>/", views.reset_password_page, name="reset_password"),
    path("api/auth/register", views.api_register, name="api_register"),
    path("api/auth/login", views.api_login, name="api_login"),
    path("api/auth/refresh", views.api_refresh, name="api_refresh"),
    path("api/auth/logout", views.api_logout, name="api_logout"),
    path("api/auth/me", views.api_me, name="api_me"),
    path("api/auth/forgot-password", views.api_forgot_password, name="api_forgot_password"),
]
