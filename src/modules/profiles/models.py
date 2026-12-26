"""Database models for TravellerProfile, Interest, and TravellerInterest."""

from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class TravelStyle(models.TextChoices):
    """Supported travel pace and style options."""

    RELAXED = "RELAXED", "Relaxed"
    ADVENTURE = "ADVENTURE", "Adventure"
    CULTURAL = "CULTURAL", "Cultural"
    BALANCED = "BALANCED", "Balanced"


class Interest(models.Model):
    """Lookup table of travel interests used on profiles, trip plans, and posts."""

    interest_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=50, unique=True)
    slug = models.SlugField(max_length=60, unique=True)

    class Meta:
        db_table = "interests"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class TravellerProfile(models.Model):
    """Extended profile details linked 1-to-1 with a User record."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        primary_key=True,
        related_name="profile",
        db_column="user_id",
    )
    bio = models.TextField(max_length=500, blank=True, default="")
    travel_style = models.CharField(
        max_length=20,
        choices=TravelStyle.choices,
        default=TravelStyle.BALANCED,
    )
    home_city = models.CharField(max_length=100, blank=True, default="")
    photo_url = models.URLField(max_length=500, blank=True, default="")
    interests = models.ManyToManyField(
        Interest,
        through="TravellerInterest",
        related_name="profiles",
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "traveller_profiles"
        ordering = ["-updated_at"]

    def __str__(self) -> str:
        return f"Profile({self.user_id})"


class TravellerInterest(models.Model):
    """Join table linking a TravellerProfile to selected Interest records."""

    profile = models.ForeignKey(
        TravellerProfile,
        on_delete=models.CASCADE,
        db_column="traveller_id",
    )
    interest = models.ForeignKey(
        Interest,
        on_delete=models.CASCADE,
        db_column="interest_id",
    )

    class Meta:
        db_table = "traveller_interests"
        constraints = [
            models.UniqueConstraint(
                fields=["profile", "interest"],
                name="uq_traveller_interest",
            )
        ]

    def __str__(self) -> str:
        return f"{self.profile_id} -> {self.interest_id}"
