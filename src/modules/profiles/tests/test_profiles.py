"""Tests for Landing Page, SSR Auth UI, Profiles, Profile APIs, and Role Home views."""

from __future__ import annotations

import json

from django.test import Client, TestCase
from django.urls import reverse

from modules.auth.models import User, UserRole
from modules.profiles.models import Interest, TravelStyle, TravellerProfile


class PagesAndSsrAuthTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.password = "TripMate@2026"

    def test_landing_page_renders_core_sections(self) -> None:
        res = self.client.get(reverse("profiles:landing"))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode("utf-8")
        self.assertIn("Travel Nepal with people and places you can trust.", html)
        self.assertIn("Four steps from first idea to finished trip", html)
        self.assertIn("Everything a trip needs in one place", html)
        self.assertIn("Reach travellers who are ready to book", html)

    def test_unauthenticated_home_and_profile_redirect_to_login(self) -> None:
        home_res = self.client.get(reverse("profiles:traveller_home"))
        self.assertEqual(home_res.status_code, 302)
        self.assertIn("/login/", home_res["Location"])

        prof_res = self.client.get(reverse("profiles:my_profile"))
        self.assertEqual(prof_res.status_code, 302)
        self.assertIn("/login/", prof_res["Location"])

    def test_ssr_register_and_login_redirect_by_role(self) -> None:
        reg_res = self.client.post(
            reverse("auth:register"),
            data={
                "role": UserRole.GUIDE,
                "username": "sherpa_guide",
                "email": "guide@example.com",
                "password": self.password,
                "terms_accepted": "on",
            },
        )
        self.assertEqual(reg_res.status_code, 302)
        self.assertEqual(reg_res["Location"], "/guide/dashboard/")

        dash_res = self.client.get(reverse("profiles:guide_dashboard"))
        self.assertEqual(dash_res.status_code, 200)
        self.assertContains(dash_res, "sherpa_guide")

        user = User.objects.get(email="guide@example.com")
        profile_res = self.client.get(reverse("profiles:profile_detail", kwargs={"slug": user.slug}))
        self.assertEqual(profile_res.status_code, 200)
        self.assertContains(profile_res, user.username)

        logout_res = self.client.post(reverse("auth:logout"))
        self.assertEqual(logout_res.status_code, 302)
        self.assertEqual(logout_res["Location"], "/")

    def test_custom_404_hides_debug_and_secrets(self) -> None:
        with self.settings(DEBUG=False):
            res = self.client.get("/nonexistent-route-xyz/")
            self.assertEqual(res.status_code, 404)
            html = res.content.decode("utf-8")
            self.assertIn("Page not found", html)
            self.assertNotIn("SECRET_KEY", html)
            self.assertNotIn("JWT_ACCESS_SECRET", html)

            api_res = self.client.get("/api/nonexistent-endpoint/")
            self.assertEqual(api_res.status_code, 404)
            self.assertEqual(api_res.json()["error"]["code"], "NOT_FOUND")


class ProfileSectionTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.password = "TripMate@2026"
        self.traveller = User.objects.create_user(
            email="aarav@example.com",
            username="aarav_sharma",
            password=self.password,
            role=UserRole.TRAVELLER,
            terms_accepted=True,
        )

    def _login(self, email: str | None = None) -> None:
        self.client.post(
            reverse("auth:api_login"),
            data=json.dumps({"email": email or self.traveller.email, "password": self.password}),
            content_type="application/json",
        )

    def test_default_interests_seeded_by_migration(self) -> None:
        self.assertGreaterEqual(Interest.objects.count(), 9)
        self.assertTrue(Interest.objects.filter(slug="trekking").exists())
        self.assertTrue(Interest.objects.filter(slug="culture").exists())

    def test_ssr_profile_get_auto_creates_profile_and_post_updates_fields(self) -> None:
        self._login()

        get_res = self.client.get(reverse("profiles:my_profile"))
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, "About you")
        self.assertContains(get_res, 'id="id_full_name"')
        self.assertContains(get_res, 'id="id_phone"')
        self.assertNotIn("account-fields-panel", get_res.content.decode("utf-8"))
        self.assertTrue(TravellerProfile.objects.filter(user=self.traveller).exists())

        post_res = self.client.post(
            reverse("profiles:my_profile"),
            data={
                "full_name": "Aarav Sharma",
                "phone": "+9779800000000",
                "bio": "Software student from Biratnagar who loves slow hill trips.",
                "travel_style": TravelStyle.ADVENTURE,
                "home_city": "Biratnagar",
                "interests": ["trekking", "culture", "food"],
            },
        )
        self.assertEqual(post_res.status_code, 302)
        self.assertEqual(post_res["Location"], "/profile/?saved=1")

        self.traveller.refresh_from_db()
        profile = TravellerProfile.objects.get(user=self.traveller)
        self.assertEqual(self.traveller.full_name, "Aarav Sharma")
        self.assertEqual(profile.home_city, "Biratnagar")
        self.assertEqual(profile.travel_style, TravelStyle.ADVENTURE)
        self.assertEqual(set(profile.interests.values_list("slug", flat=True)), {"trekking", "culture", "food"})

        after_res = self.client.get("/profile/?saved=1")
        self.assertContains(after_res, "Your profile changes have been saved.")
        self.assertContains(after_res, "Aarav Sharma")
        self.assertContains(after_res, "+9779800000000")
        self.assertContains(after_res, "Biratnagar")

    def test_api_profiles_me_requires_auth_and_updates_safely(self) -> None:
        unauth = self.client.get(reverse("profiles:api_my_profile"))
        self.assertEqual(unauth.status_code, 401)
        self.assertEqual(unauth.json()["error"]["code"], "UNAUTHORIZED")

        self._login()
        get_res = self.client.get(reverse("profiles:api_my_profile"))
        self.assertEqual(get_res.status_code, 200)
        self.assertEqual(get_res.json()["data"]["username"], "aarav_sharma")
        self.assertNotIn("password", get_res.json()["data"])

        patch_res = self.client.patch(
            reverse("profiles:api_my_profile"),
            data=json.dumps(
                {
                    "full_name": "Aarav S.",
                    "phone": "9811111111",
                    "bio": "Trekking around Pokhara.",
                    "travel_style": "CULTURAL",
                    "home_city": "Pokhara",
                    "interests": ["photography", "temples"],
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(patch_res.status_code, 200)
        body = patch_res.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["home_city"], "Pokhara")
        self.assertEqual(body["data"]["travel_style"], "CULTURAL")
        selected = [item["slug"] for item in body["data"]["interests"] if item["selected"]]
        self.assertEqual(set(selected), {"photography", "temples"})

    def test_api_profile_rejects_invalid_interest_or_style(self) -> None:
        self._login()
        bad_style = self.client.patch(
            reverse("profiles:api_my_profile"),
            data=json.dumps({"travel_style": "INVALID_MODE"}),
            content_type="application/json",
        )
        self.assertEqual(bad_style.status_code, 400)
        self.assertEqual(bad_style.json()["error"]["code"], "VALIDATION_ERROR")

        bad_interest = self.client.patch(
            reverse("profiles:api_my_profile"),
            data=json.dumps({"interests": ["nonexistent_tag"]}),
            content_type="application/json",
        )
        self.assertEqual(bad_interest.status_code, 400)
        self.assertEqual(bad_interest.json()["error"]["code"], "VALIDATION_ERROR")

    def test_api_profile_by_slug_returns_public_profile_or_404(self) -> None:
        self._login()
        ok_res = self.client.get(reverse("profiles:api_profile_detail", kwargs={"slug": self.traveller.slug}))
        self.assertEqual(ok_res.status_code, 200)
        self.assertEqual(ok_res.json()["data"]["slug"], self.traveller.slug)

        missing_res = self.client.get(reverse("profiles:api_profile_detail", kwargs={"slug": "no-such-user"}))
        self.assertEqual(missing_res.status_code, 404)
        self.assertEqual(missing_res.json()["error"]["code"], "NOT_FOUND")
