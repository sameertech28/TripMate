"""URL routing for landing page, role homes, and profile slugs."""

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
    path("u/<slug:slug>/", views.profile_by_slug, name="profile_detail"),
    path("coming-soon/<slug:slug>/", views.coming_soon_page, name="coming_soon"),
]
