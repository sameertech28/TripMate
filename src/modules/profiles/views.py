"""Transport views for Landing page, Role Dashboards, and Profile pages/APIs."""

from __future__ import annotations

from django.http import Http404, HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_http_methods

from core.exceptions import DomainError, NotFoundDomainError
from core.responses import extract_field_errors, json_error, json_ok, parse_json_body
from core.security.permissions import require_auth, require_role
from modules.auth.models import UserRole
from modules.auth.services import AuthService
from modules.profiles.dtos import validate_profile_update_input
from modules.profiles.models import TravelStyle
from modules.profiles.services import ProfileService

ROLE_NAV_ITEMS: dict[str, list[dict[str, str]]] = {
    UserRole.HOTEL: [
        {"key": "dashboard", "label": "Dashboard", "icon": "home", "url": "/hotel/dashboard/"},
        {"key": "rooms", "label": "Room types", "icon": "bed", "url": "/coming-soon/room-types/"},
        {"key": "requests", "label": "Booking requests", "icon": "list", "url": "/coming-soon/booking-requests/"},
        {"key": "chat", "label": "Chat", "icon": "chat", "url": "/coming-soon/chat/"},
        {"key": "ratings", "label": "Ratings", "icon": "star", "url": "/coming-soon/ratings/"},
        {"key": "profile", "label": "Profile", "icon": "user", "url": "/profile/"},
    ],
    UserRole.GUIDE: [
        {"key": "dashboard", "label": "Dashboard", "icon": "home", "url": "/guide/dashboard/"},
        {"key": "listing", "label": "My listing", "icon": "map", "url": "/coming-soon/my-listing/"},
        {"key": "requests", "label": "Booking requests", "icon": "list", "url": "/coming-soon/booking-requests/"},
        {"key": "chat", "label": "Chat", "icon": "chat", "url": "/coming-soon/chat/"},
        {"key": "ratings", "label": "Ratings", "icon": "star", "url": "/coming-soon/ratings/"},
        {"key": "profile", "label": "Profile", "icon": "user", "url": "/profile/"},
    ],
    UserRole.ADMIN: [
        {"key": "overview", "label": "Overview", "icon": "home", "url": "/admin-panel/"},
        {"key": "verification", "label": "Verification", "icon": "shield", "url": "/coming-soon/verification-queue/"},
        {"key": "posts", "label": "Posts", "icon": "image", "url": "/coming-soon/posts/"},
        {"key": "users", "label": "Users", "icon": "users", "url": "/coming-soon/users/"},
        {"key": "analytics", "label": "Analytics", "icon": "chart", "url": "/coming-soon/analytics/"},
        {"key": "profile", "label": "Profile", "icon": "user", "url": "/profile/"},
    ],
    UserRole.TRAVELLER: [
        {"key": "home", "label": "Home", "icon": "home", "url": "/home/"},
        {"key": "trip_plan", "label": "Trip plan", "icon": "calendar", "url": "/coming-soon/trip-plan/"},
        {"key": "matches", "label": "Matches", "icon": "users", "url": "/coming-soon/matches/"},
        {"key": "stays", "label": "Stays and guides", "icon": "bed", "url": "/coming-soon/stays-and-guides/"},
        {"key": "bookings", "label": "Bookings", "icon": "list", "url": "/coming-soon/bookings/"},
        {"key": "chat", "label": "Chat", "icon": "chat", "url": "/coming-soon/chat/"},
        {"key": "ai", "label": "AI assistant", "icon": "spark", "url": "/coming-soon/ai-assistant/"},
        {"key": "community", "label": "Community", "icon": "image", "url": "/coming-soon/community/"},
        {"key": "expenses", "label": "Expenses", "icon": "receipt", "url": "/coming-soon/expenses/"},
        {"key": "profile", "label": "Profile", "icon": "user", "url": "/profile/"},
    ],
}

FEATURE_META: dict[str, dict[str, str]] = {
    "trip-plan": {"title": "Trip plan", "desc": "Plan your destination, dates, budget, and travel interests."},
    "matches": {"title": "Matches", "desc": "View verified travel companions ranked by a 100-point match score."},
    "stays-and-guides": {"title": "Stays and guides", "desc": "Search and filter verified hotels and licensed guides across Nepal."},
    "bookings": {"title": "Bookings", "desc": "Manage room availability checks, booking requests, and held deposits."},
    "chat": {"title": "Chat", "desc": "Real-time 1-on-1 and trip group messaging with saved history."},
    "ai-assistant": {"title": "AI assistant", "desc": "Ask travel questions answered strictly from real TripMate listings."},
    "community": {"title": "Community", "desc": "Share travel photos and follow fellow travellers across Nepal."},
    "expenses": {"title": "Expenses", "desc": "Log shared trip expenses and settle balances fairly."},
    "room-types": {"title": "Room types", "desc": "Manage hotel room types, nightly rates, and capacity."},
    "booking-requests": {"title": "Booking requests", "desc": "Accept or decline incoming traveller booking requests."},
    "my-listing": {"title": "My listing", "desc": "Manage your guide profile, skills, locations, and daily rate."},
    "ratings": {"title": "Ratings", "desc": "View two-way trust ratings revealed after both parties submit."},
    "verification-queue": {"title": "Verification queue", "desc": "Review uploaded user documents and approve or reject verification."},
    "posts": {"title": "Moderation", "desc": "Review reported community posts and moderate content."},
    "users": {"title": "Users", "desc": "Manage user accounts, roles, and verification status."},
    "analytics": {"title": "Analytics", "desc": "Platform booking metrics, trust scores, and activity reports."},
}


def _time_greeting() -> str:
    hour = timezone.localtime().hour
    if hour < 12:
        return "Good morning"
    if hour < 17:
        return "Good afternoon"
    return "Good evening"


def _build_nav_items(role: str, active_key: str) -> list[dict[str, str | bool]]:
    base_items = ROLE_NAV_ITEMS.get(role, ROLE_NAV_ITEMS[UserRole.TRAVELLER])
    return [{**item, "active": item["key"] == active_key} for item in base_items]


def _render_role_dashboard(request: HttpRequest, template: str, title: str, active_key: str, extra: dict | None = None) -> HttpResponse:
    context = {
        "page_title": title,
        "user_dto": AuthService.to_user_dto(request.user),
        "nav_items": _build_nav_items(request.user.role, active_key),
    }
    if extra:
        context.update(extra)
    return render(request, template, context)


@require_GET
def landing_page(request: HttpRequest) -> HttpResponse:
    user_dto = AuthService.to_user_dto(request.user) if request.user.is_authenticated else None
    home_url = AuthService.get_role_redirect_url(request.user.role) if user_dto else "/home/"
    return render(request, "profiles/landing.html", {"user_dto": user_dto, "home_url": home_url})


@require_GET
@require_role([UserRole.TRAVELLER])
def traveller_home(request: HttpRequest) -> HttpResponse:
    return _render_role_dashboard(request, "profiles/home_traveller.html", "Home", "home", {"greeting": _time_greeting()})


@require_GET
@require_role([UserRole.HOTEL])
def hotel_dashboard(request: HttpRequest) -> HttpResponse:
    return _render_role_dashboard(request, "profiles/dashboard_hotel.html", "Dashboard", "dashboard")


@require_GET
@require_role([UserRole.GUIDE])
def guide_dashboard(request: HttpRequest) -> HttpResponse:
    return _render_role_dashboard(request, "profiles/dashboard_guide.html", "Dashboard", "dashboard")


@require_GET
@require_role([UserRole.ADMIN])
def admin_overview(request: HttpRequest) -> HttpResponse:
    return _render_role_dashboard(request, "profiles/dashboard_admin.html", "Overview", "overview")


@require_GET
@require_auth
def role_home_redirect(request: HttpRequest) -> HttpResponse:
    return redirect(AuthService.get_role_redirect_url(request.user.role))


@never_cache
@require_http_methods(["GET", "POST"])
@require_auth
def my_profile_page(request: HttpRequest) -> HttpResponse:
    field_errors: dict[str, str] = {}
    general_error = ""

    if request.method == "POST":
        try:
            dto = validate_profile_update_input(request.POST)
            ProfileService.update_my_profile(request.user, dto)
            return redirect("/profile/?saved=1")
        except DomainError as exc:
            field_errors = extract_field_errors(exc)
            if not field_errors:
                general_error = exc.message

    profile_dto = ProfileService.get_my_profile(request.user)
    travel_styles = [{"value": s.value, "label": s.label} for s in TravelStyle]
    return render(
        request,
        "profiles/profile.html",
        {
            "page_title": "Profile",
            "user_dto": AuthService.to_user_dto(request.user),
            "profile_dto": profile_dto,
            "travel_styles": travel_styles,
            "field_errors": field_errors,
            "general_error": general_error,
            "saved_success": request.GET.get("saved") == "1",
            "nav_items": _build_nav_items(request.user.role, "profile"),
        },
    )


@never_cache
@require_GET
@require_auth
def profile_by_slug(request: HttpRequest, slug: str) -> HttpResponse:
    try:
        profile_dto = ProfileService.get_profile_by_slug(slug)
    except NotFoundDomainError as exc:
        raise Http404("Profile not found") from exc

    viewer_dto = AuthService.to_user_dto(request.user)
    return render(
        request,
        "profiles/profile_detail.html",
        {
            "page_title": profile_dto.display_name,
            "user_dto": viewer_dto,
            "profile_dto": profile_dto,
            "is_own_profile": viewer_dto.id == profile_dto.user_id,
            "home_url": AuthService.get_role_redirect_url(request.user.role),
            "nav_items": _build_nav_items(request.user.role, "profile"),
        },
    )


@csrf_exempt
@require_http_methods(["GET", "PUT", "PATCH"])
@require_auth
def api_my_profile(request: HttpRequest) -> JsonResponse:
    current = ProfileService.get_my_profile(request.user)
    if request.method == "GET":
        return json_ok(data=current, message="Profile fetched successfully.")

    payload = parse_json_body(request)
    try:
        dto = validate_profile_update_input(payload, existing=current, partial=(request.method == "PATCH"))
        updated = ProfileService.update_my_profile(request.user, dto)
    except DomainError as exc:
        return json_error(exc.code, exc.message, exc.default_status, details=exc.details)

    return json_ok(data=updated, message="Profile updated successfully.")


@require_GET
@require_auth
def api_profile_by_slug(request: HttpRequest, slug: str) -> JsonResponse:
    try:
        profile_dto = ProfileService.get_profile_by_slug(slug)
    except DomainError as exc:
        return json_error(exc.code, exc.message, exc.default_status, details=exc.details)
    return json_ok(data=profile_dto, message="Profile fetched successfully.")


@require_GET
@require_auth
def coming_soon_page(request: HttpRequest, slug: str) -> HttpResponse:
    meta = FEATURE_META.get(slug, {"title": "Feature unavailable", "desc": "This section is currently being prepared."})
    slug_map = {
        "stays-and-guides": "stays",
        "ai-assistant": "ai",
        "room-types": "rooms",
        "booking-requests": "requests",
        "my-listing": "listing",
        "verification-queue": "verification",
    }
    active_key = slug_map.get(slug, slug.replace("-", "_"))
    return _render_role_dashboard(
        request,
        "profiles/coming_soon.html",
        meta["title"],
        active_key,
        {"feature_meta": meta, "home_url": AuthService.get_role_redirect_url(request.user.role)},
    )
