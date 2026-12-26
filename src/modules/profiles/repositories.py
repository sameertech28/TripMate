"""Persistence layer for Interest and TravellerProfile queries."""

from __future__ import annotations

from typing import Optional

from django.db import transaction

from modules.auth.models import User
from modules.profiles.models import Interest, TravellerInterest, TravellerProfile


class InterestRepository:
    @staticmethod
    def list_all() -> list[Interest]:
        return list(Interest.objects.all().order_by("name"))

    @staticmethod
    def get_by_slugs(slugs: list[str]) -> list[Interest]:
        if not slugs:
            return []
        return list(Interest.objects.filter(slug__in=slugs).order_by("name"))


class ProfileRepository:
    @staticmethod
    def get_or_create_for_user(user: User) -> TravellerProfile:
        profile, _ = TravellerProfile.objects.get_or_create(user=user)
        return (
            TravellerProfile.objects.select_related("user")
            .prefetch_related("interests")
            .get(pk=profile.pk)
        )

    @staticmethod
    def get_by_user_slug(slug: str) -> Optional[TravellerProfile]:
        user = User.objects.filter(slug=slug, is_active=True).first()
        if user is None:
            return None
        return ProfileRepository.get_or_create_for_user(user)

    @staticmethod
    @transaction.atomic
    def update_profile(
        *,
        user: User,
        full_name: str,
        phone: str,
        bio: str,
        travel_style: str,
        home_city: str,
        interests: list[Interest],
    ) -> TravellerProfile:
        user.full_name = full_name
        user.phone = phone
        user.save(update_fields=["full_name", "phone", "updated_at"])

        profile, _ = TravellerProfile.objects.get_or_create(user=user)
        profile.bio = bio
        profile.travel_style = travel_style
        profile.home_city = home_city
        profile.save(update_fields=["bio", "travel_style", "home_city", "updated_at"])

        TravellerInterest.objects.filter(profile=profile).delete()
        links: list[TravellerInterest] = []
        for interest in interests:
            links.append(TravellerInterest(profile=profile, interest=interest))
        if links:
            TravellerInterest.objects.bulk_create(links)

        return (
            TravellerProfile.objects.select_related("user")
            .prefetch_related("interests")
            .get(pk=profile.pk)
        )
