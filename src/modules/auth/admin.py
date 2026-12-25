"""Django admin registration for User and RefreshSession."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from modules.auth.models import RefreshSession, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "slug", "email", "role", "is_verified", "trust_score", "is_active", "created_at")
    list_filter = ("role", "is_verified", "is_active")
    search_fields = ("username", "slug", "email", "full_name")
    ordering = ("-created_at",)
    readonly_fields = ("user_id", "created_at", "updated_at")
    fieldsets = (
        (None, {"fields": ("user_id", "email", "username", "slug", "password")}),
        ("Profile & Role", {"fields": ("full_name", "phone", "role", "is_verified", "trust_score", "rating_count", "terms_accepted")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "username", "role", "password")}),
    )


@admin.register(RefreshSession)
class RefreshSessionAdmin(admin.ModelAdmin):
    list_display = ("session_id", "user", "expires_at", "revoked_at", "created_at")
    list_filter = ("revoked_at",)
    search_fields = ("user__email", "user__username")
    readonly_fields = ("session_id", "token_hash", "created_at")
