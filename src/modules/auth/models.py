"""Database models for User and RefreshSession."""

from __future__ import annotations

import uuid
from decimal import Decimal

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils.text import slugify


class UserRole(models.TextChoices):
    TRAVELLER = "TRAVELLER", "Traveller"
    HOTEL = "HOTEL", "Hotel owner"
    GUIDE = "GUIDE", "Guide"
    ADMIN = "ADMIN", "Administrator"


PUBLIC_REGISTRATION_ROLES = {
    UserRole.TRAVELLER,
    UserRole.HOTEL,
    UserRole.GUIDE,
}


def _generate_unique_user_slug(model_cls: type["User"], username: str, exclude_pk: uuid.UUID | None = None) -> str:
    base = slugify(username) or "traveller"
    candidate = base[:52]
    counter = 1
    qs = model_cls.objects.all()
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)
    while qs.filter(slug=candidate).exists():
        suffix = f"-{counter}"
        candidate = f"{base[: 52 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


class UserManager(BaseUserManager["User"]):
    use_in_migrations = True

    def create_user(
        self,
        email: str,
        username: str,
        password: str | None = None,
        role: str = UserRole.TRAVELLER,
        **extra_fields: object,
    ) -> "User":
        if not email:
            raise ValueError("Users must have an email address.")
        if not username:
            raise ValueError("Users must have a username.")

        normalized_email = self.normalize_email(email).lower()
        clean_username = username.strip()
        user = self.model(
            email=normalized_email,
            username=clean_username,
            role=role,
            **extra_fields,
        )
        if not user.slug:
            user.slug = _generate_unique_user_slug(self.model, clean_username)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(
        self,
        email: str,
        username: str,
        password: str | None = None,
        **extra_fields: object,
    ) -> "User":
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_verified", True)
        extra_fields.setdefault("terms_accepted", True)
        return self.create_user(
            email=email,
            username=username,
            password=password,
            role=UserRole.ADMIN,
            **extra_fields,
        )


class User(AbstractBaseUser, PermissionsMixin):
    user_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=60, unique=True, blank=True)
    email = models.EmailField(max_length=255, unique=True)
    full_name = models.CharField(max_length=120, blank=True, default="")
    phone = models.CharField(max_length=20, blank=True, default="")
    role = models.CharField(max_length=20, choices=UserRole.choices, default=UserRole.TRAVELLER)
    is_verified = models.BooleanField(default=False)
    trust_score = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal("0.00"))
    rating_count = models.PositiveIntegerField(default=0)
    terms_accepted = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        db_table = "users"
        ordering = ["-created_at"]

    def save(self, *args: object, **kwargs: object) -> None:
        if not self.slug:
            self.slug = _generate_unique_user_slug(User, self.username, exclude_pk=self.pk)
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.username} ({self.role})"


class RefreshSession(models.Model):
    session_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="refresh_sessions")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    ip_address = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "refresh_sessions"
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"RefreshSession({self.user_id}, revoked={self.revoked_at is not None})"
