"""JWT authentication middleware and httpOnly cookie helpers."""

from __future__ import annotations

from typing import Any, Callable

from django.contrib.auth.models import AnonymousUser
from django.http import HttpRequest, HttpResponse

from core.config.env import env
from core.exceptions import AuthenticationDomainError

ACCESS_COOKIE_NAME = "tripmate_access"
REFRESH_COOKIE_NAME = "tripmate_refresh"


def set_auth_cookies(
    response: HttpResponse,
    access_token: str,
    refresh_token: str,
    access_ttl_seconds: int,
    refresh_ttl_seconds: int,
) -> None:
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=access_ttl_seconds,
        httponly=True,
        secure=env.cookie_secure,
        samesite="Lax",
        path="/",
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=refresh_ttl_seconds,
        httponly=True,
        secure=env.cookie_secure,
        samesite="Lax",
        path="/",
    )


def clear_auth_cookies(response: HttpResponse) -> None:
    response.delete_cookie(ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(REFRESH_COOKIE_NAME, path="/")


def _extract_bearer_token(request: HttpRequest) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None

    token = auth_header[7:].strip()
    if not token:
        return None
    return token


def _authenticate_with_access_token(request: HttpRequest, access_token: str) -> None:
    from modules.auth.repositories import UserRepository
    from modules.auth.services import TokenService

    try:
        claims = TokenService.verify_access_token(access_token)
    except AuthenticationDomainError:
        return

    user = UserRepository.get_active_by_id(claims["sub"])
    if user is not None:
        request.user = user
        request.auth_claims = claims


def _try_rotate_browser_session(request: HttpRequest) -> Any:
    """Refresh expired browser cookies transparently on HTML page visits."""
    from modules.auth.repositories import UserRepository
    from modules.auth.services import AuthService

    refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)
    if not refresh_token:
        return None

    user_agent = request.headers.get("User-Agent", "")[:255]
    ip_address = request.META.get("REMOTE_ADDR", "")[:64]

    try:
        auth_result = AuthService.refresh_session(
            raw_refresh_token=refresh_token,
            user_agent=user_agent,
            ip_address=ip_address,
        )
    except AuthenticationDomainError:
        return None

    user = UserRepository.get_active_by_id(auth_result.user.id)
    if user is None:
        return None

    request.user = user
    return auth_result.tokens


class JwtAuthMiddleware:
    """Authenticate requests via Authorization Bearer header or httpOnly JWT cookies."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # Let Django's session auth handle the built-in admin panel
        if request.path.startswith("/django-admin/"):
            return self.get_response(request)

        request.user = AnonymousUser()
        request.auth_claims = None
        rotated_tokens = None

        bearer_token = _extract_bearer_token(request)
        if bearer_token:
            access_token = bearer_token
        else:
            access_token = request.COOKIES.get(ACCESS_COOKIE_NAME)

        if access_token:
            _authenticate_with_access_token(request, access_token)

        is_browser_route = not request.path.startswith("/api/")
        if not request.user.is_authenticated and not bearer_token and is_browser_route:
            rotated_tokens = _try_rotate_browser_session(request)

        response = self.get_response(request)

        if rotated_tokens is not None:
            set_auth_cookies(
                response=response,
                access_token=rotated_tokens.access_token,
                refresh_token=rotated_tokens.refresh_token,
                access_ttl_seconds=rotated_tokens.access_expires_in_seconds,
                refresh_ttl_seconds=rotated_tokens.refresh_expires_in_seconds,
            )

        return response
