"""Root URL routing for TripMate."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("", include("modules.profiles.urls")),
    path("", include("modules.auth.urls")),
]

handler404 = "core.exceptions.custom_404_view"
handler500 = "core.exceptions.custom_500_view"
