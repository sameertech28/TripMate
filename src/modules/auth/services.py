"""Domain services for authentication, JWT issuing, and password reset."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

import jwt
from django.conf import settings
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode

from core.config.env import env
from core.exceptions import (
    AuthenticationDomainError,
    ConflictDomainError,
    ValidationDomainError,
)
from core.security.hashing import hash_token, verify_password
from modules.auth.dtos import (
    AuthSessionResultDto,
    AuthTokensDto,
    ForgotPasswordRequestDto,
    LoginRequestDto,
    RegisterRequestDto,
    ResetPasswordRequestDto,
    UserResponseDto,
)
from modules.auth.models import User, UserRole
from modules.auth.repositories import RefreshSessionRepository, UserRepository

ROLE_REDIRECT_MAP: dict[str, str] = {
    UserRole.TRAVELLER: "/home/",
    UserRole.HOTEL: "/hotel/dashboard/",
    UserRole.GUIDE: "/guide/dashboard/",
    UserRole.ADMIN: "/admin-panel/",
}

ROLE_LABEL_MAP: dict[str, str] = {
    UserRole.TRAVELLER: "Traveller",
    UserRole.HOTEL: "Hotel owner",
    UserRole.GUIDE: "Guide",
    UserRole.ADMIN: "Administrator",
}


class TokenService:
    ALGORITHM = "HS256"

    @classmethod
    def issue_access_token(cls, user: User) -> tuple[str, int]:
        ttl_seconds = env.access_token_ttl_minutes * 60
        now = timezone.now()
        expires_at = now + timedelta(seconds=ttl_seconds)

        payload = {
            "sub": str(user.user_id),
            "role": user.role,
            "type": "access",
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        }
        token = jwt.encode(payload, env.jwt_access_secret, algorithm=cls.ALGORITHM)
        return token, ttl_seconds

    @classmethod
    def issue_refresh_token(cls, user: User, session_id: uuid.UUID) -> tuple[str, int, datetime]:
        ttl_seconds = env.refresh_token_ttl_days * 24 * 60 * 60
        now = timezone.now()
        expires_at = now + timedelta(seconds=ttl_seconds)

        payload = {
            "sub": str(user.user_id),
            "jti": str(session_id),
            "type": "refresh",
            "iat": int(now.timestamp()),
            "exp": int(expires_at.timestamp()),
        }
        token = jwt.encode(payload, env.jwt_refresh_secret, algorithm=cls.ALGORITHM)
        return token, ttl_seconds, expires_at

    @classmethod
    def verify_access_token(cls, token: str) -> dict[str, Any]:
        try:
            claims = jwt.decode(token, env.jwt_access_secret, algorithms=[cls.ALGORITHM])
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationDomainError("Access token has expired.", code="TOKEN_EXPIRED") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationDomainError("Invalid access token.", code="TOKEN_INVALID") from exc

        if claims.get("type") != "access" or not claims.get("sub"):
            raise AuthenticationDomainError("Malformed access token claims.", code="TOKEN_INVALID")

        return claims

    @classmethod
    def verify_refresh_token(cls, token: str) -> dict[str, Any]:
        try:
            claims = jwt.decode(token, env.jwt_refresh_secret, algorithms=[cls.ALGORITHM])
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationDomainError("Refresh token has expired.", code="REFRESH_EXPIRED") from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationDomainError("Invalid refresh token.", code="REFRESH_INVALID") from exc

        if claims.get("type") != "refresh" or not claims.get("sub") or not claims.get("jti"):
            raise AuthenticationDomainError("Malformed refresh token claims.", code="REFRESH_INVALID")

        return claims


class AuthService:
    @staticmethod
    def _display_name(user: User) -> str:
        full_name = user.full_name.strip()
        if full_name:
            return full_name
        return user.username

    @staticmethod
    def _initials(display_name: str) -> str:
        cleaned = display_name.replace("_", " ").replace(".", " ")
        words: list[str] = []
        for word in cleaned.split():
            if word:
                words.append(word)

        if len(words) >= 2:
            return (words[0][0] + words[1][0]).upper()
        if len(words) == 1:
            return words[0][:2].upper()
        return "TM"

    @classmethod
    def to_user_dto(cls, user: User) -> UserResponseDto:
        display_name = cls._display_name(user)
        initials = cls._initials(display_name)
        role_label = ROLE_LABEL_MAP.get(user.role, user.role.title())

        return UserResponseDto(
            id=str(user.user_id),
            username=user.username,
            slug=user.slug,
            email=user.email,
            full_name=user.full_name,
            display_name=display_name,
            initials=initials,
            phone=user.phone,
            role=user.role,
            role_label=role_label,
            is_verified=user.is_verified,
            trust_score=f"{user.trust_score:.1f}",
            rating_count=user.rating_count,
            created_at=user.created_at.isoformat(),
        )

    @staticmethod
    def get_role_redirect_url(role: str) -> str:
        return ROLE_REDIRECT_MAP.get(role.upper(), "/home/")

    @classmethod
    def _issue_session_bundle(
        cls,
        user: User,
        user_agent: str = "",
        ip_address: str = "",
    ) -> AuthSessionResultDto:
        session_id = uuid.uuid4()
        access_token, access_ttl = TokenService.issue_access_token(user)
        refresh_token, refresh_ttl, expires_at = TokenService.issue_refresh_token(user, session_id)

        RefreshSessionRepository.create_session(
            session_id=str(session_id),
            user=user,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
            user_agent=user_agent[:255],
            ip_address=ip_address[:64],
        )

        tokens = AuthTokensDto(
            access_token=access_token,
            refresh_token=refresh_token,
            access_expires_in_seconds=access_ttl,
            refresh_expires_in_seconds=refresh_ttl,
        )
        return AuthSessionResultDto(
            user=cls.to_user_dto(user),
            tokens=tokens,
            redirect_url=cls.get_role_redirect_url(user.role),
        )

    @classmethod
    @transaction.atomic
    def register(
        cls,
        dto: RegisterRequestDto,
        user_agent: str = "",
        ip_address: str = "",
    ) -> AuthSessionResultDto:
        if UserRepository.exists_email(dto.email):
            raise ConflictDomainError(
                message="An account with this email already exists.",
                code="EMAIL_TAKEN",
                details={"fields": {"email": "An account with this email already exists."}},
            )

        if UserRepository.exists_username(dto.username):
            raise ConflictDomainError(
                message="This username is already taken.",
                code="USERNAME_TAKEN",
                details={"fields": {"username": "This username is already taken."}},
            )

        user = UserRepository.create_user(
            username=dto.username,
            email=dto.email,
            password=dto.password,
            role=dto.role,
            terms_accepted=dto.terms_accepted,
            full_name=dto.full_name,
            phone=dto.phone,
            is_verified=False,
        )
        return cls._issue_session_bundle(user, user_agent=user_agent, ip_address=ip_address)

    @classmethod
    def login(
        cls,
        dto: LoginRequestDto,
        user_agent: str = "",
        ip_address: str = "",
    ) -> AuthSessionResultDto:
        user = UserRepository.get_by_email(dto.email)
        if user is None or not user.is_active:
            raise AuthenticationDomainError(
                message="Invalid email or password.",
                code="INVALID_CREDENTIALS",
            )

        if not verify_password(dto.password, user.password):
            raise AuthenticationDomainError(
                message="Invalid email or password.",
                code="INVALID_CREDENTIALS",
            )

        return cls._issue_session_bundle(user, user_agent=user_agent, ip_address=ip_address)

    @classmethod
    @transaction.atomic
    def refresh_session(
        cls,
        raw_refresh_token: str,
        user_agent: str = "",
        ip_address: str = "",
    ) -> AuthSessionResultDto:
        if not raw_refresh_token:
            raise AuthenticationDomainError("Refresh token missing.", code="REFRESH_MISSING")

        claims = TokenService.verify_refresh_token(raw_refresh_token)
        token_hash = hash_token(raw_refresh_token)
        session = RefreshSessionRepository.get_valid_by_hash(token_hash)

        if session is None or str(session.user.user_id) != claims["sub"]:
            raise AuthenticationDomainError(
                "Refresh session has been revoked or expired.",
                code="REFRESH_REVOKED",
            )

        # Rotate token: revoke old session row and create a new one
        RefreshSessionRepository.revoke_session(session)
        return cls._issue_session_bundle(session.user, user_agent=user_agent, ip_address=ip_address)

    @staticmethod
    def logout(raw_refresh_token: str | None) -> None:
        if not raw_refresh_token:
            return
        token_hash = hash_token(raw_refresh_token)
        RefreshSessionRepository.revoke_by_hash(token_hash)

    @classmethod
    def get_current_user_dto(cls, user: User) -> UserResponseDto:
        return cls.to_user_dto(user)


class PasswordResetService:
    @staticmethod
    def request_reset(dto: ForgotPasswordRequestDto, base_url: str) -> str | None:
        user = UserRepository.get_by_email(dto.email)
        if user is None or not user.is_active:
            return None

        uid = urlsafe_base64_encode(force_bytes(str(user.user_id)))
        token = default_token_generator.make_token(user)
        reset_url = f"{base_url.rstrip('/')}/reset-password/{uid}/{token}/"

        body = (
            f"Hi {user.username},\n\n"
            f"Use the link below to reset your TripMate password:\n{reset_url}\n\n"
            "If you did not request this, you can safely ignore this email."
        )
        send_mail(
            subject="Reset your TripMate password",
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=True,
        )

        if settings.DEBUG:
            return reset_url
        return None

    @staticmethod
    @transaction.atomic
    def confirm_reset(dto: ResetPasswordRequestDto) -> None:
        try:
            decoded_bytes = urlsafe_base64_decode(dto.uid)
            user_id = force_str(decoded_bytes)
        except Exception as exc:
            raise ValidationDomainError("Invalid password reset link.") from exc

        user = UserRepository.get_active_by_id(user_id)
        if user is None:
            raise ValidationDomainError("This password reset link is invalid or has expired.")

        if not default_token_generator.check_token(user, dto.token):
            raise ValidationDomainError("This password reset link is invalid or has expired.")

        UserRepository.update_password(user, dto.new_password)
        RefreshSessionRepository.revoke_all_for_user(user)
