"""Transport views for Landing page, Home, Role Dashboards, and Profile slug shell."""

from __future__ import annotations

from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from core.security.permissions import require_auth, require_role
from modules.auth.models import UserRole
from modules.auth.repositories import UserRepository
from modules.auth.services import AuthService


def _time_greeting() -> str:
    current_hour = timezone.localtime().hour
    if current_hour < 12:
        return "Good morning"
    if current_hour < 17:
        return "Good afternoon"
    return "Good evening"


def _build_nav_items(role: str, active_key: str) -> list[dict[str, str | bool]]:
    if role == UserRole.HOTEL:
        items: list[dict[str, str | bool]] = [
            {"key": "dashboard", "label": "Dashboard", "icon": "home", "url": "/hotel/dashboard/"},
            {"key": "rooms", "label": "Room types", "icon": "bed", "url": "/coming-soon/room-types/"},
            {"key": "requests", "label": "Booking requests", "icon": "list", "url": "/coming-soon/booking-requests/"},
            {"key": "chat", "label": "Chat", "icon": "chat", "url": "/coming-soon/chat/"},
            {"key": "ratings", "label": "Ratings", "icon": "star", "url": "/coming-soon/ratings/"},
            {"key": "profile", "label": "Profile", "icon": "user", "url": "/coming-soon/profile/"},
        ]
    elif role == UserRole.GUIDE:
        items = [
            {"key": "dashboard", "label": "Dashboard", "icon": "home", "url": "/guide/dashboard/"},
            {"key": "listing", "label": "My listing", "icon": "map", "url": "/coming-soon/my-listing/"},
            {"key": "requests", "label": "Booking requests", "icon": "list", "url": "/coming-soon/booking-requests/"},
            {"key": "chat", "label": "Chat", "icon": "chat", "url": "/coming-soon/chat/"},
            {"key": "ratings", "label": "Ratings", "icon": "star", "url": "/coming-soon/ratings/"},
            {"key": "profile", "label": "Profile", "icon": "user", "url": "/coming-soon/profile/"},
        ]
    elif role == UserRole.ADMIN:
        items = [
            {"key": "overview", "label": "Overview", "icon": "home", "url": "/admin-panel/"},
            {"key": "verification", "label": "Verification", "icon": "shield", "url": "/coming-soon/verification-queue/"},
            {"key": "posts", "label": "Posts", "icon": "image", "url": "/coming-soon/posts/"},
            {"key": "users", "label": "Users", "icon": "users", "url": "/coming-soon/users/"},
            {"key": "analytics", "label": "Analytics", "icon": "chart", "url": "/coming-soon/analytics/"},
        ]
    else:
        items = [
            {"key": "home", "label": "Home", "icon": "home", "url": "/home/"},
            {"key": "trip_plan", "label": "Trip plan", "icon": "calendar", "url": "/coming-soon/trip-plan/"},
            {"key": "matches", "label": "Matches", "icon": "users", "url": "/coming-soon/matches/"},
            {"key": "stays", "label": "Stays and guides", "icon": "bed", "url": "/coming-soon/stays-and-guides/"},
            {"key": "bookings", "label": "Bookings", "icon": "list", "url": "/coming-soon/bookings/"},
            {"key": "chat", "label": "Chat", "icon": "chat", "url": "/coming-soon/chat/"},
            {"key": "ai", "label": "AI assistant", "icon": "spark", "url": "/coming-soon/ai-assistant/"},
            {"key": "community", "label": "Community", "icon": "image", "url": "/coming-soon/community/"},
            {"key": "expenses", "label": "Expenses", "icon": "receipt", "url": "/coming-soon/expenses/"},
            {"key": "profile", "label": "Profile", "icon": "user", "url": "/coming-soon/profile/"},
        ]

    for item in items:
        item["active"] = item["key"] == active_key
    return items


@require_GET
def landing_page(request: HttpRequest) -> HttpResponse:
    user_dto = None
    home_url = "/home/"

    if request.user.is_authenticated:
        user_dto = AuthService.to_user_dto(request.user)
        home_url = AuthService.get_role_redirect_url(request.user.role)

    context = {
        "user_dto": user_dto,
        "home_url": home_url,
    }
    return render(request, "profiles/landing.html", context)


@require_GET
@require_role([UserRole.TRAVELLER])
def traveller_home(request: HttpRequest) -> HttpResponse:
    user_dto = AuthService.to_user_dto(request.user)
    context = {
        "page_title": "Home",
        "user_dto": user_dto,
        "greeting": _time_greeting(),
        "nav_items": _build_nav_items(UserRole.TRAVELLER, "home"),
    }
    return render(request, "profiles/home_traveller.html", context)


@require_GET
@require_role([UserRole.HOTEL])
def hotel_dashboard(request: HttpRequest) -> HttpResponse:
    user_dto = AuthService.to_user_dto(request.user)
    context = {
        "page_title": "Dashboard",
        "user_dto": user_dto,
        "nav_items": _build_nav_items(UserRole.HOTEL, "dashboard"),
    }
    return render(request, "profiles/dashboard_hotel.html", context)


@require_GET
@require_role([UserRole.GUIDE])
def guide_dashboard(request: HttpRequest) -> HttpResponse:
    user_dto = AuthService.to_user_dto(request.user)
    context = {
        "page_title": "Dashboard",
        "user_dto": user_dto,
        "nav_items": _build_nav_items(UserRole.GUIDE, "dashboard"),
    }
    return render(request, "profiles/dashboard_guide.html", context)


@require_GET
@require_role([UserRole.ADMIN])
def admin_overview(request: HttpRequest) -> HttpResponse:
    user_dto = AuthService.to_user_dto(request.user)
    context = {
        "page_title": "Overview",
        "user_dto": user_dto,
        "nav_items": _build_nav_items(UserRole.ADMIN, "overview"),
    }
    return render(request, "profiles/dashboard_admin.html", context)


@require_GET
@require_auth
def role_home_redirect(request: HttpRequest) -> HttpResponse:
    destination = AuthService.get_role_redirect_url(request.user.role)
    return redirect(destination)


@require_GET
@require_auth
def profile_by_slug(request: HttpRequest, slug: str) -> HttpResponse:
    target_user = UserRepository.get_active_by_slug(slug)
    if target_user is None:
        raise Http404("Profile not found")

    viewer_dto = AuthService.to_user_dto(request.user)
    profile_dto = AuthService.to_user_dto(target_user)
    context = {
        "page_title": profile_dto.display_name,
        "user_dto": viewer_dto,
        "profile_dto": profile_dto,
        "is_own_profile": viewer_dto.id == profile_dto.id,
        "home_url": AuthService.get_role_redirect_url(request.user.role),
        "nav_items": _build_nav_items(request.user.role, "profile"),
    }
    return render(request, "profiles/profile_detail.html", context)


FEATURE_META: dict[str, dict[str, str]] = {
    "trip-plan": {"title": "Trip plan", "desc": "Plan your destination, dates, budget, and travel interests."},
    "matches": {"title": "Matches", "desc": "View verified travel companions ranked by a 100-point match score."},
    "stays-and-guides": {"title": "Stays and guides", "desc": "Search and filter verified hotels and licensed guides across Nepal."},
    "bookings": {"title": "Bookings", "desc": "Manage room availability checks, booking requests, and held deposits."},
    "chat": {"title": "Chat", "desc": "Real-time 1-on-1 and trip group messaging with saved history."},
    "ai-assistant": {"title": "AI assistant", "desc": "Ask travel questions answered strictly from real TripMate listings."},
    "community": {"title": "Community", "desc": "Share travel photos and follow fellow travellers across Nepal."},
    "expenses": {"title": "Expenses", "desc": "Log shared trip expenses and settle balances fairly."},
    "profile": {"title": "Profile & verification", "desc": "Upload your ID or business licence for admin verification."},
    "room-types": {"title": "Room types", "desc": "Manage hotel room types, nightly rates, and capacity."},
    "booking-requests": {"title": "Booking requests", "desc": "Accept or decline incoming traveller booking requests."},
    "my-listing": {"title": "My listing", "desc": "Manage your guide profile, skills, locations, and daily rate."},
    "ratings": {"title": "Ratings", "desc": "View two-way trust ratings revealed after both parties submit."},
    "verification-queue": {"title": "Verification queue", "desc": "Review uploaded user documents and approve or reject verification."},
    "posts": {"title": "Moderation", "desc": "Review reported community posts and moderate content."},
    "users": {"title": "Users", "desc": "Manage user accounts, roles, and verification status."},
    "analytics": {"title": "Analytics", "desc": "Platform booking metrics, trust scores, and activity reports."},
}


@require_GET
@require_auth
def coming_soon_page(request: HttpRequest, slug: str) -> HttpResponse:
    default_meta = {
        "title": "Feature unavailable",
        "desc": "This section is currently being prepared.",
    }
    meta = FEATURE_META.get(slug, default_meta)

    slug_to_nav_key = {
        "stays-and-guides": "stays",
        "ai-assistant": "ai",
        "room-types": "rooms",
        "booking-requests": "requests",
        "my-listing": "listing",
        "verification-queue": "verification",
    }
    active_key = slug_to_nav_key.get(slug, slug.replace("-", "_"))

    user_dto = AuthService.to_user_dto(request.user)
    context = {
        "page_title": meta["title"],
        "feature_meta": meta,
        "user_dto": user_dto,
        "home_url": AuthService.get_role_redirect_url(request.user.role),
        "nav_items": _build_nav_items(request.user.role, active_key),
    }
    return render(request, "profiles/coming_soon.html", context)
