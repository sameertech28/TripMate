"""URL routing for landing page, role homes, profiles, and profile APIs."""

from django.urls import path

from modules.profiles import views

app_name = "profiles"

urlpatterns = [
    path("", views.landing_page, name="landing"),
    path("dashboard/", views.role_home_redirect, name="role_redirect"),
    path("home/", views.traveller_home, name="traveller_home"),
    path("hotel/dashboard/", views.hotel_dashboard, name="hotel_dashboard"),
    path("guide/dashboard/", views.guide_dashboard, name="guide_dashboard"),
    path("admin-panel/", views.admin_overview, name="admin_overview"),
    path("profile/", views.my_profile_page, name="my_profile"),
    path("u/<slug:slug>/", views.profile_by_slug, name="profile_detail"),
    path("api/profiles/me", views.api_my_profile, name="api_my_profile"),
    path("api/profiles/<slug:slug>", views.api_profile_by_slug, name="api_profile_detail"),
    path("coming-soon/<slug:slug>/", views.coming_soon_page, name="coming_soon"),
]
