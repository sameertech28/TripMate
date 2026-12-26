"""Request/Response DTO contracts and validation for profiles."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from core.exceptions import ValidationDomainError
from modules.profiles.models import TravelStyle

VALID_STYLES = {s.value for s in TravelStyle}
FIELD_LIMITS = {
    "full_name": (120, "Full name must be 120 characters or fewer."),
    "phone": (20, "Phone number must be 20 characters or fewer."),
    "bio": (500, "Bio must be 500 characters or fewer."),
    "home_city": (100, "Home city must be 100 characters or fewer."),
}


@dataclass(frozen=True)
class InterestDto:
    id: str
    name: str
    slug: str
    selected: bool = False


@dataclass(frozen=True)
class ProfileResponseDto:
    user_id: str
    username: str
    slug: str
    email: str
    full_name: str
    display_name: str
    initials: str
    phone: str
    role: str
    role_label: str
    is_verified: bool
    trust_score: str
    rating_count: int
    trips_count: int
    joined_label: str
    bio: str
    travel_style: str
    travel_style_label: str
    home_city: str
    photo_url: str
    interests: list[InterestDto]


@dataclass(frozen=True)
class UpdateProfileRequestDto:
    full_name: str
    phone: str
    bio: str
    travel_style: str
    home_city: str
    interest_slugs: list[str]


def _read_text(data: Mapping[str, Any], key: str, fallback: str = "") -> str:
    if key not in data:
        return fallback
    value = data.get(key)
    return "" if value is None else str(value).strip()


def _read_interests(data: Mapping[str, Any], fallback: list[str] | None = None) -> list[str]:
    if hasattr(data, "getlist"):
        raw = data.getlist("interests")
    elif "interests" not in data and fallback is not None:
        return fallback
    else:
        val = data.get("interests", [])
        raw = val.split(",") if isinstance(val, str) else (val if isinstance(val, list) else [])

    slugs: list[str] = []
    for item in raw:
        slug = str(item).strip().lower()
        if slug and slug not in slugs:
            slugs.append(slug)
    return slugs


def validate_profile_update_input(
    data: Mapping[str, Any],
    existing: ProfileResponseDto | None = None,
    partial: bool = False,
) -> UpdateProfileRequestDto:
    errors: dict[str, str] = {}

    if partial and existing is not None:
        selected_existing = [i.slug for i in existing.interests if i.selected]
        full_name = _read_text(data, "full_name", existing.full_name)
        phone = _read_text(data, "phone", existing.phone)
        bio = _read_text(data, "bio", existing.bio)
        home_city = _read_text(data, "home_city", existing.home_city)
        travel_style = _read_text(data, "travel_style", existing.travel_style).upper()
        interest_slugs = _read_interests(data, fallback=selected_existing)
    else:
        full_name = _read_text(data, "full_name")
        phone = _read_text(data, "phone")
        bio = _read_text(data, "bio")
        home_city = _read_text(data, "home_city")
        travel_style = (_read_text(data, "travel_style") or TravelStyle.BALANCED).upper()
        interest_slugs = _read_interests(data)

    values = {"full_name": full_name, "phone": phone, "bio": bio, "home_city": home_city}
    for field, (limit, msg) in FIELD_LIMITS.items():
        if len(values[field]) > limit:
            errors[field] = msg

    if travel_style not in VALID_STYLES:
        errors["travel_style"] = "Please choose a valid travel style."
    if len(interest_slugs) > 12:
        errors["interests"] = "Please select at most 12 interests."

    if errors:
        raise ValidationDomainError(
            message=next(iter(errors.values())),
            code="VALIDATION_ERROR",
            details={"fields": errors},
        )

    return UpdateProfileRequestDto(
        full_name=full_name,
        phone=phone,
        bio=bio,
        travel_style=travel_style,
        home_city=home_city,
        interest_slugs=interest_slugs,
    )
