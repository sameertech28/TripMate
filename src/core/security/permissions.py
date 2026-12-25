"""Authentication (401) and role-based authorization (403) guards."""

from __future__ import annotations

from functools import wraps
from typing import Callable, Iterable
from urllib.parse import urlencode

from django.http import HttpRequest, HttpResponse
from django.shortcuts import redirect, render

from core.responses import json_error


def _unauthenticated_response(request: HttpRequest) -> HttpResponse:
    if request.path.startswith("/api/"):
        return json_error(
            code="UNAUTHORIZED",
            message="Authentication credentials were not provided or are invalid.",
            status_code=401,
        )

    query = urlencode({"next": request.get_full_path()})
    return redirect(f"/login/?{query}")


def require_auth(view_func: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
    """Require an authenticated user (401 for API, login redirect for HTML)."""

    @wraps(view_func)
    def _wrapped(request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return _unauthenticated_response(request)
        return view_func(request, *args, **kwargs)

    return _wrapped


def require_role(
    allowed_roles: Iterable[str],
) -> Callable[[Callable[..., HttpResponse]], Callable[..., HttpResponse]]:
    """Require authentication (401) and matching user role (403 Forbidden)."""
    allowed_set: set[str] = set()
    for role in allowed_roles:
        allowed_set.add(role.upper())

    def _decorator(view_func: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
        @wraps(view_func)
        def _wrapped(request: HttpRequest, *args: object, **kwargs: object) -> HttpResponse:
            user = getattr(request, "user", None)
            if user is None or not user.is_authenticated:
                return _unauthenticated_response(request)

            user_role = getattr(user, "role", "").upper()
            if user_role not in allowed_set:
                if request.path.startswith("/api/"):
                    return json_error(
                        code="FORBIDDEN",
                        message="You do not have permission to access this resource.",
                        status_code=403,
                    )

                from modules.auth.services import AuthService

                context = {
                    "user_dto": AuthService.to_user_dto(user),
                    "home_url": AuthService.get_role_redirect_url(user_role),
                }
                return render(request, "errors/403.html", context, status=403)

            return view_func(request, *args, **kwargs)

        return _wrapped

    return _decorator
