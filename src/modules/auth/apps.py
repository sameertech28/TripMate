"""App configuration for auth domain slice."""

from django.apps import AppConfig


class AuthConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "modules.auth"
    label = "tripmate_auth"
