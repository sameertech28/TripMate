"""Tests for Landing Page, SSR Auth UI, Profile slugs, and Role Home views."""

from __future__ import annotations

from django.test import Client, TestCase
from django.urls import reverse

from modules.auth.models import User, UserRole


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

    def test_unauthenticated_home_redirects_to_login(self) -> None:
        res = self.client.get(reverse("profiles:traveller_home"))
        self.assertEqual(res.status_code, 302)
        self.assertIn("/login/", res["Location"])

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

        # Profile slug lookup works
        user = User.objects.get(email="guide@example.com")
        profile_res = self.client.get(reverse("profiles:profile_detail", kwargs={"slug": user.slug}))
        self.assertEqual(profile_res.status_code, 200)
        self.assertContains(profile_res, user.slug)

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
