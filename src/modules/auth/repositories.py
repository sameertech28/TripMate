"""Persistence layer for User and RefreshSession."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Optional

from django.utils import timezone

from modules.auth.models import RefreshSession, User


class UserRepository:
    @staticmethod
    def get_by_id(user_id: str) -> Optional[User]:
        return User.objects.filter(user_id=user_id).first()

    @staticmethod
    def get_active_by_id(user_id: str) -> Optional[User]:
        return User.objects.filter(user_id=user_id, is_active=True).first()

    @staticmethod
    def get_active_by_slug(slug: str) -> Optional[User]:
        return User.objects.filter(slug=slug, is_active=True).first()

    @staticmethod
    def get_by_email(email: str) -> Optional[User]:
        return User.objects.filter(email__iexact=email.strip()).first()

    @staticmethod
    def exists_email(email: str) -> bool:
        return User.objects.filter(email__iexact=email.strip()).exists()

    @staticmethod
    def exists_username(username: str) -> bool:
        return User.objects.filter(username__iexact=username.strip()).exists()

    @staticmethod
    def create_user(
        *,
        username: str,
        email: str,
        password: str,
        role: str,
        terms_accepted: bool,
        full_name: str = "",
        phone: str = "",
        is_verified: bool = False,
        trust_score: Decimal = Decimal("0.00"),
    ) -> User:
        return User.objects.create_user(
            email=email,
            username=username,
            password=password,
            role=role,
            terms_accepted=terms_accepted,
            full_name=full_name,
            phone=phone,
            is_verified=is_verified,
            trust_score=trust_score,
        )

    @staticmethod
    def update_password(user: User, new_password: str) -> None:
        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])


class RefreshSessionRepository:
    @staticmethod
    def create_session(
        *,
        session_id: str,
        user: User,
        token_hash: str,
        expires_at: datetime,
        user_agent: str = "",
        ip_address: str = "",
    ) -> RefreshSession:
        return RefreshSession.objects.create(
            session_id=session_id,
            user=user,
            token_hash=token_hash,
            expires_at=expires_at,
            user_agent=user_agent,
            ip_address=ip_address,
        )

    @staticmethod
    def get_valid_by_hash(token_hash: str) -> Optional[RefreshSession]:
        now = timezone.now()
        return (
            RefreshSession.objects.select_related("user")
            .filter(
                token_hash=token_hash,
                revoked_at__isnull=True,
                expires_at__gt=now,
                user__is_active=True,
            )
            .first()
        )

    @staticmethod
    def revoke_session(session: RefreshSession) -> None:
        if session.revoked_at is None:
            session.revoked_at = timezone.now()
            session.save(update_fields=["revoked_at"])

    @staticmethod
    def revoke_by_hash(token_hash: str) -> None:
        RefreshSession.objects.filter(token_hash=token_hash, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )

    @staticmethod
    def revoke_all_for_user(user: User) -> int:
        return RefreshSession.objects.filter(user=user, revoked_at__isnull=True).update(
            revoked_at=timezone.now()
        )
