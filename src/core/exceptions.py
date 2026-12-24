"""Domain exceptions and safe HTTP error handlers."""

from __future__ import annotations

from typing import Any, Callable

from django.http import HttpRequest, HttpResponse
from django.shortcuts import render

from core.responses import json_error


class DomainError(Exception):
    code: str = "DOMAIN_ERROR"
    default_status: int = 400

    def __init__(self, message: str, code: str | None = None, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        if code is not None:
            self.code = code
        self.details = details


class ValidationDomainError(DomainError):
    code = "VALIDATION_ERROR"
    default_status = 400


class AuthenticationDomainError(DomainError):
    code = "UNAUTHORIZED"
    default_status = 401


class AuthorizationDomainError(DomainError):
    code = "FORBIDDEN"
    default_status = 403


class ConflictDomainError(DomainError):
    code = "CONFLICT"
    default_status = 409


class NotFoundDomainError(DomainError):
    code = "NOT_FOUND"
    default_status = 404


class DomainExceptionMiddleware:
    """Translate DomainError exceptions into standard JSON envelopes on /api/*."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        return self.get_response(request)

    def process_exception(self, request: HttpRequest, exception: Exception) -> HttpResponse | None:
        if isinstance(exception, DomainError) and request.path.startswith("/api/"):
            return json_error(
                code=exception.code,
                message=exception.message,
                status_code=exception.default_status,
                details=exception.details,
            )
        return None


def custom_404_view(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    if request.path.startswith("/api/"):
        return json_error(code="NOT_FOUND", message="Resource not found.", status_code=404)

    home_url = "/"
    if getattr(request, "user", None) and request.user.is_authenticated:
        from modules.auth.services import AuthService

        home_url = AuthService.get_role_redirect_url(request.user.role)

    return render(request, "errors/404.html", {"home_url": home_url}, status=404)


def custom_500_view(request: HttpRequest) -> HttpResponse:
    if request.path.startswith("/api/"):
        return json_error(code="INTERNAL_ERROR", message="An unexpected error occurred.", status_code=500)
    return render(request, "errors/500.html", status=500)
