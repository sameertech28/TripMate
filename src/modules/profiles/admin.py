"""Django admin registration for Interest and TravellerProfile."""

from django.contrib import admin

from modules.profiles.models import Interest, TravellerInterest, TravellerProfile


@admin.register(Interest)
class InterestAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "interest_id")
    search_fields = ("name", "slug")
    ordering = ("name",)


@admin.register(TravellerProfile)
class TravellerProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "travel_style", "home_city", "updated_at")
    list_filter = ("travel_style",)
    search_fields = ("user__username", "user__email", "home_city")
    readonly_fields = ("created_at", "updated_at")


@admin.register(TravellerInterest)
class TravellerInterestAdmin(admin.ModelAdmin):
    list_display = ("profile", "interest")
    search_fields = ("profile__user__username", "interest__name")
