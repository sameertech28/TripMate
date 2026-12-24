"""Request/Response DTO contracts and input validation for auth."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Mapping

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email

from core.exceptions import ValidationDomainError
from modules.auth.models import PUBLIC_REGISTRATION_ROLES, UserRole

USERNAME_PATTERN = re.compile(r"^[a-zA-Z0-9_.-]{3,30}$")


@dataclass(frozen=True)
class RegisterRequestDto:
    username: str
    email: str
    password: str
    role: str
    terms_accepted: bool
    full_name: str = ""
    phone: str = ""


@dataclass(frozen=True)
class LoginRequestDto:
    email: str
    password: str


@dataclass(frozen=True)
class ForgotPasswordRequestDto:
    email: str


@dataclass(frozen=True)
class ResetPasswordRequestDto:
    uid: str
    token: str
    new_password: str


@dataclass(frozen=True)
class UserResponseDto:
    id: str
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
    created_at: str


@dataclass(frozen=True)
class AuthTokensDto:
    access_token: str
    refresh_token: str
    access_expires_in_seconds: int
    refresh_expires_in_seconds: int


@dataclass(frozen=True)
class AuthSessionResultDto:
    user: UserResponseDto
    tokens: AuthTokensDto
    redirect_url: str


def _read_text(data: Mapping[str, Any], key: str) -> str:
    value = data.get(key)
    if value is None:
        return ""
    return str(value).strip()


def _read_bool(data: Mapping[str, Any], key: str) -> bool:
    value = data.get(key)
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes", "on"}
    return False


def _raise_field_errors(errors: dict[str, str]) -> None:
    first_error = next(iter(errors.values()))
    raise ValidationDomainError(
        message=first_error,
        code="VALIDATION_ERROR",
        details={"fields": errors},
    )


def validate_register_input(data: Mapping[str, Any]) -> RegisterRequestDto:
    errors: dict[str, str] = {}

    username = _read_text(data, "username")
    email = _read_text(data, "email").lower()
    raw_password = data.get("password")
    password = "" if raw_password is None else str(raw_password)
    raw_role = _read_text(data, "role").upper()
    role = raw_role if raw_role else UserRole.TRAVELLER
    full_name = _read_text(data, "full_name")
    phone = _read_text(data, "phone")
    terms_accepted = _read_bool(data, "terms_accepted")

    if not username:
        errors["username"] = "Please choose a username."
    elif not USERNAME_PATTERN.match(username):
        errors["username"] = (
            "Username must be 3-30 characters using letters, numbers, dots, underscores, or hyphens."
        )

    if not email:
        errors["email"] = "Please enter your email address."
    else:
        try:
            validate_email(email)
        except DjangoValidationError:
            errors["email"] = "Please enter a valid email address."

    if not password:
        errors["password"] = "Please enter a password."
    elif len(password) < 8:
        errors["password"] = "Password must be at least 8 characters long."
    else:
        try:
            validate_password(password)
        except DjangoValidationError as exc:
            errors["password"] = " ".join(exc.messages)

    if role not in PUBLIC_REGISTRATION_ROLES:
        errors["role"] = "Please choose Traveller, Hotel owner, or Guide."

    if not terms_accepted:
        errors["terms_accepted"] = "You must agree to the terms and privacy policy."

    if errors:
        _raise_field_errors(errors)

    return RegisterRequestDto(
        username=username,
        email=email,
        password=password,
        role=role,
        terms_accepted=terms_accepted,
        full_name=full_name,
        phone=phone,
    )


def validate_login_input(data: Mapping[str, Any]) -> LoginRequestDto:
    errors: dict[str, str] = {}

    email = _read_text(data, "email").lower()
    raw_password = data.get("password")
    password = "" if raw_password is None else str(raw_password)

    if not email:
        errors["email"] = "Please enter your email address."
    else:
        try:
            validate_email(email)
        except DjangoValidationError:
            errors["email"] = "Please enter a valid email address."

    if not password:
        errors["password"] = "Please enter your password."

    if errors:
        _raise_field_errors(errors)

    return LoginRequestDto(email=email, password=password)


def validate_forgot_password_input(data: Mapping[str, Any]) -> ForgotPasswordRequestDto:
    email = _read_text(data, "email").lower()
    if not email:
        _raise_field_errors({"email": "Please enter your email address."})

    try:
        validate_email(email)
    except DjangoValidationError:
        _raise_field_errors({"email": "Please enter a valid email address."})

    return ForgotPasswordRequestDto(email=email)


def validate_reset_password_input(data: Mapping[str, Any]) -> ResetPasswordRequestDto:
    uid = _read_text(data, "uid")
    token = _read_text(data, "token")
    raw_new_password = data.get("new_password")
    new_password = "" if raw_new_password is None else str(raw_new_password)
    raw_confirm = data.get("confirm_password")
    confirm_password = "" if raw_confirm is None else str(raw_confirm)

    errors: dict[str, str] = {}
    if not uid or not token:
        errors["token"] = "This password reset link is invalid or incomplete."

    if len(new_password) < 8:
        errors["new_password"] = "Password must be at least 8 characters long."
    else:
        try:
            validate_password(new_password)
        except DjangoValidationError as exc:
            errors["new_password"] = " ".join(exc.messages)

    if confirm_password and new_password != confirm_password:
        errors["confirm_password"] = "Passwords do not match."

    if errors:
        _raise_field_errors(errors)

    return ResetPasswordRequestDto(uid=uid, token=token, new_password=new_password)
