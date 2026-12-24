"""Transport layer for SSR auth pages and JSON auth APIs."""

from __future__ import annotations

import json
from typing import Any

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from core.exceptions import DomainError
from core.responses import json_error, json_ok
from core.security.auth_middleware import REFRESH_COOKIE_NAME, clear_auth_cookies, set_auth_cookies
from core.security.permissions import require_auth
from modules.auth.dtos import (
    AuthTokensDto,
    validate_forgot_password_input,
    validate_login_input,
    validate_register_input,
    validate_reset_password_input,
)
from modules.auth.models import PUBLIC_REGISTRATION_ROLES, UserRole
from modules.auth.services import AuthService, PasswordResetService


def _client_meta(request: HttpRequest) -> tuple[str, str]:
    user_agent = request.headers.get("User-Agent", "")[:255]
    forwarded_header = request.headers.get("X-Forwarded-For", "")

    if forwarded_header:
        ip_address = forwarded_header.split(",")[0].strip()
    else:
        ip_address = request.META.get("REMOTE_ADDR", "")

    return user_agent, ip_address[:64]


def _parse_json_body(request: HttpRequest) -> dict[str, Any]:
    if not request.body:
        return {}

    try:
        raw_text = request.body.decode("utf-8")
        parsed = json.loads(raw_text)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}

    if isinstance(parsed, dict):
        return parsed
    return {}


def _extract_field_errors(exc: DomainError) -> dict[str, str]:
    if not isinstance(exc.details, dict):
        return {}

    raw_fields = exc.details.get("fields")
    if not isinstance(raw_fields, dict):
        return {}

    cleaned: dict[str, str] = {}
    for key, value in raw_fields.items():
        cleaned[str(key)] = str(value)
    return cleaned


def _safe_next_url(request: HttpRequest, fallback: str) -> str:
    candidate = request.POST.get("next") or request.GET.get("next") or ""
    if not candidate:
        return fallback

    allowed_hosts = {request.get_host()}
    if url_has_allowed_host_and_scheme(candidate, allowed_hosts=allowed_hosts):
        return candidate
    return fallback


def _attach_session_cookies(response: HttpResponse, tokens: AuthTokensDto) -> None:
    set_auth_cookies(
        response=response,
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        access_ttl_seconds=tokens.access_expires_in_seconds,
        refresh_ttl_seconds=tokens.refresh_expires_in_seconds,
    )


def _read_refresh_token(request: HttpRequest, payload: dict[str, Any]) -> str:
    cookie_token = request.COOKIES.get(REFRESH_COOKIE_NAME)
    if cookie_token:
        return cookie_token

    body_token = payload.get("refreshToken")
    if body_token is None:
        return ""
    return str(body_token)


# --- SSR Auth Pages ---


@require_http_methods(["GET", "POST"])
def register_page(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect(AuthService.get_role_redirect_url(request.user.role))

    preselected_role = request.GET.get("role", UserRole.TRAVELLER).upper()
    if preselected_role not in PUBLIC_REGISTRATION_ROLES:
        preselected_role = UserRole.TRAVELLER

    form_data = {
        "role": preselected_role,
        "username": "",
        "email": "",
        "terms_accepted": True,
    }
    field_errors: dict[str, str] = {}
    general_error = ""

    if request.method == "POST":
        form_data = {
            "role": request.POST.get("role", UserRole.TRAVELLER).upper(),
            "username": request.POST.get("username", "").strip(),
            "email": request.POST.get("email", "").strip(),
            "terms_accepted": request.POST.get("terms_accepted") in {"on", "true", "1"},
        }
        try:
            dto = validate_register_input(request.POST)
            user_agent, ip_address = _client_meta(request)
            result = AuthService.register(dto, user_agent=user_agent, ip_address=ip_address)
            response = redirect(result.redirect_url)
            _attach_session_cookies(response, result.tokens)
            return response
        except DomainError as exc:
            field_errors = _extract_field_errors(exc)
            if not field_errors:
                general_error = exc.message

    context = {
        "form_data": form_data,
        "field_errors": field_errors,
        "general_error": general_error,
        "roles": [
            {"value": UserRole.TRAVELLER, "label": "Traveller"},
            {"value": UserRole.HOTEL, "label": "Hotel owner"},
            {"value": UserRole.GUIDE, "label": "Guide"},
        ],
    }
    return render(request, "auth/register.html", context)


@require_http_methods(["GET", "POST"])
def login_page(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect(AuthService.get_role_redirect_url(request.user.role))

    form_data = {"email": ""}
    field_errors: dict[str, str] = {}
    general_error = ""
    next_url = request.GET.get("next", "")

    if request.method == "POST":
        form_data = {"email": request.POST.get("email", "").strip()}
        next_url = request.POST.get("next", "")
        try:
            dto = validate_login_input(request.POST)
            user_agent, ip_address = _client_meta(request)
            result = AuthService.login(dto, user_agent=user_agent, ip_address=ip_address)
            destination = _safe_next_url(request, result.redirect_url)
            response = redirect(destination)
            _attach_session_cookies(response, result.tokens)
            return response
        except DomainError as exc:
            field_errors = _extract_field_errors(exc)
            if not field_errors:
                general_error = exc.message

    context = {
        "form_data": form_data,
        "field_errors": field_errors,
        "general_error": general_error,
        "next_url": next_url,
    }
    return render(request, "auth/login.html", context)


@require_POST
def logout_page(request: HttpRequest) -> HttpResponse:
    raw_refresh = request.COOKIES.get(REFRESH_COOKIE_NAME)
    AuthService.logout(raw_refresh)
    response = redirect("profiles:landing")
    clear_auth_cookies(response)
    return response


@require_http_methods(["GET", "POST"])
def forgot_password_page(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect(AuthService.get_role_redirect_url(request.user.role))

    email = ""
    field_errors: dict[str, str] = {}
    sent = False
    dev_reset_url: str | None = None

    if request.method == "POST":
        email = request.POST.get("email", "").strip()
        try:
            dto = validate_forgot_password_input(request.POST)
            base_url = f"{request.scheme}://{request.get_host()}"
            dev_reset_url = PasswordResetService.request_reset(dto, base_url=base_url)
            sent = True
        except DomainError as exc:
            field_errors = _extract_field_errors(exc)

    context = {
        "email": email,
        "field_errors": field_errors,
        "sent": sent,
        "dev_reset_url": dev_reset_url,
    }
    return render(request, "auth/forgot_password.html", context)


@require_http_methods(["GET", "POST"])
def reset_password_page(request: HttpRequest, uid: str, token: str) -> HttpResponse:
    field_errors: dict[str, str] = {}
    general_error = ""
    reset_done = False

    if request.method == "POST":
        payload = {
            "uid": uid,
            "token": token,
            "new_password": request.POST.get("new_password", ""),
            "confirm_password": request.POST.get("confirm_password", ""),
        }
        try:
            dto = validate_reset_password_input(payload)
            PasswordResetService.confirm_reset(dto)
            reset_done = True
        except DomainError as exc:
            field_errors = _extract_field_errors(exc)
            if not field_errors:
                general_error = exc.message

    context = {
        "uid": uid,
        "token": token,
        "field_errors": field_errors,
        "general_error": general_error,
        "reset_done": reset_done,
    }
    return render(request, "auth/reset_password.html", context)


# --- JSON Auth APIs ---


@csrf_exempt
@require_POST
def api_register(request: HttpRequest) -> JsonResponse:
    payload = _parse_json_body(request)
    try:
        dto = validate_register_input(payload)
        user_agent, ip_address = _client_meta(request)
        result = AuthService.register(dto, user_agent=user_agent, ip_address=ip_address)
    except DomainError as exc:
        return json_error(exc.code, exc.message, exc.default_status, details=exc.details)

    response_data = {
        "user": result.user,
        "accessToken": result.tokens.access_token,
        "expiresIn": result.tokens.access_expires_in_seconds,
        "redirectUrl": result.redirect_url,
    }
    response = json_ok(data=response_data, message="Account created successfully.", status_code=201)
    _attach_session_cookies(response, result.tokens)
    return response


@csrf_exempt
@require_POST
def api_login(request: HttpRequest) -> JsonResponse:
    payload = _parse_json_body(request)
    try:
        dto = validate_login_input(payload)
        user_agent, ip_address = _client_meta(request)
        result = AuthService.login(dto, user_agent=user_agent, ip_address=ip_address)
    except DomainError as exc:
        return json_error(exc.code, exc.message, exc.default_status, details=exc.details)

    response_data = {
        "user": result.user,
        "accessToken": result.tokens.access_token,
        "expiresIn": result.tokens.access_expires_in_seconds,
        "redirectUrl": result.redirect_url,
    }
    response = json_ok(data=response_data, message="Logged in successfully.", status_code=200)
    _attach_session_cookies(response, result.tokens)
    return response


@csrf_exempt
@require_POST
def api_refresh(request: HttpRequest) -> JsonResponse:
    payload = _parse_json_body(request)
    raw_refresh = _read_refresh_token(request, payload)

    try:
        user_agent, ip_address = _client_meta(request)
        result = AuthService.refresh_session(
            raw_refresh_token=raw_refresh,
            user_agent=user_agent,
            ip_address=ip_address,
        )
    except DomainError as exc:
        response = json_error(exc.code, exc.message, exc.default_status, details=exc.details)
        clear_auth_cookies(response)
        return response

    response_data = {
        "user": result.user,
        "accessToken": result.tokens.access_token,
        "expiresIn": result.tokens.access_expires_in_seconds,
    }
    response = json_ok(data=response_data, message="Token refreshed.", status_code=200)
    _attach_session_cookies(response, result.tokens)
    return response


@csrf_exempt
@require_POST
def api_logout(request: HttpRequest) -> JsonResponse:
    payload = _parse_json_body(request)
    raw_refresh = _read_refresh_token(request, payload)
    AuthService.logout(raw_refresh)

    response = json_ok(data=None, message="Logged out successfully.", status_code=200)
    clear_auth_cookies(response)
    return response


@require_GET
@require_auth
def api_me(request: HttpRequest) -> JsonResponse:
    user_dto = AuthService.get_current_user_dto(request.user)
    return json_ok(data=user_dto, message="Authenticated user fetched.", status_code=200)


@csrf_exempt
@require_POST
def api_forgot_password(request: HttpRequest) -> JsonResponse:
    payload = _parse_json_body(request)
    try:
        dto = validate_forgot_password_input(payload)
        base_url = f"{request.scheme}://{request.get_host()}"
        PasswordResetService.request_reset(dto, base_url=base_url)
    except DomainError as exc:
        return json_error(exc.code, exc.message, exc.default_status, details=exc.details)

    return json_ok(
        data=None,
        message="If an account exists for that email, a reset link has been sent.",
        status_code=200,
    )
