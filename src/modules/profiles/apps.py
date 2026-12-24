"""App configuration for profiles & dashboard shells."""

from django.apps import AppConfig


class ProfilesConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "modules.profiles"
