"""Domain services for profile retrieval, updates, and sanitized DTO mapping."""

from __future__ import annotations

from core.exceptions import NotFoundDomainError, ValidationDomainError
from modules.auth.models import User
from modules.auth.services import AuthService
from modules.profiles.dtos import InterestDto, ProfileResponseDto, UpdateProfileRequestDto
from modules.profiles.models import TravelStyle, TravellerProfile
from modules.profiles.repositories import InterestRepository, ProfileRepository


class ProfileService:
    @staticmethod
    def _build_interest_list(profile: TravellerProfile) -> list[InterestDto]:
        selected_slugs = {item.slug for item in profile.interests.all()}
        return [
            InterestDto(
                id=str(item.interest_id),
                name=item.name,
                slug=item.slug,
                selected=item.slug in selected_slugs,
            )
            for item in InterestRepository.list_all()
        ]

    @classmethod
    def to_profile_dto(cls, profile: TravellerProfile) -> ProfileResponseDto:
        user_dto = AuthService.to_user_dto(profile.user)
        return ProfileResponseDto(
            user_id=user_dto.id,
            username=user_dto.username,
            slug=user_dto.slug,
            email=user_dto.email,
            full_name=user_dto.full_name,
            display_name=user_dto.display_name,
            initials=user_dto.initials,
            phone=user_dto.phone,
            role=user_dto.role,
            role_label=user_dto.role_label,
            is_verified=user_dto.is_verified,
            trust_score=user_dto.trust_score,
            rating_count=user_dto.rating_count,
            trips_count=0,
            joined_label=profile.user.created_at.strftime("%b %Y"),
            bio=profile.bio,
            travel_style=profile.travel_style,
            travel_style_label=TravelStyle(profile.travel_style).label,
            home_city=profile.home_city,
            photo_url=profile.photo_url,
            interests=cls._build_interest_list(profile),
        )

    @classmethod
    def get_my_profile(cls, user: User) -> ProfileResponseDto:
        return cls.to_profile_dto(ProfileRepository.get_or_create_for_user(user))

    @classmethod
    def get_profile_by_slug(cls, slug: str) -> ProfileResponseDto:
        profile = ProfileRepository.get_by_user_slug(slug)
        if profile is None:
            raise NotFoundDomainError("User profile not found.")
        return cls.to_profile_dto(profile)

    @classmethod
    def update_my_profile(cls, user: User, dto: UpdateProfileRequestDto) -> ProfileResponseDto:
        matched_interests = InterestRepository.get_by_slugs(dto.interest_slugs)
        if len(matched_interests) != len(dto.interest_slugs):
            raise ValidationDomainError(
                message="One or more selected interests are invalid.",
                code="VALIDATION_ERROR",
                details={"fields": {"interests": "One or more selected interests are invalid."}},
            )

        updated = ProfileRepository.update_profile(
            user=user,
            full_name=dto.full_name,
            phone=dto.phone,
            bio=dto.bio,
            travel_style=dto.travel_style,
            home_city=dto.home_city,
            interests=matched_interests,
        )
        return cls.to_profile_dto(updated)
