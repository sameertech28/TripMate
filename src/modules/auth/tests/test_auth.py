"""Tests for Authentication, User slugs, Dual-Token Sessions, and RBAC."""

from __future__ import annotations

import json
import re

from django.test import Client, TestCase
from django.urls import reverse

from core.security.auth_middleware import ACCESS_COOKIE_NAME, REFRESH_COOKIE_NAME
from modules.auth.models import RefreshSession, User, UserRole


class AuthApiAndRbacTests(TestCase):
    def setUp(self) -> None:
        self.client = Client()
        self.password = "StrongPass123!"

    def test_register_api_creates_hashed_user_slug_and_cookies(self) -> None:
        response = self.client.post(
            reverse("auth:api_register"),
            data=json.dumps(
                {
                    "username": "Sagar_Thapa",
                    "email": "Sagar@Example.com",
                    "password": self.password,
                    "role": "TRAVELLER",
                    "terms_accepted": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 201)
        body = response.json()
        self.assertTrue(body["success"])
        self.assertEqual(body["data"]["user"]["email"], "sagar@example.com")
        self.assertEqual(body["data"]["user"]["slug"], "sagar_thapa")
        self.assertEqual(body["data"]["redirectUrl"], "/home/")
        self.assertNotIn("password", body["data"]["user"])

        self.assertIn(ACCESS_COOKIE_NAME, response.cookies)
        self.assertIn(REFRESH_COOKIE_NAME, response.cookies)
        self.assertTrue(response.cookies[ACCESS_COOKIE_NAME]["httponly"])
        self.assertTrue(response.cookies[REFRESH_COOKIE_NAME]["httponly"])

        user = User.objects.get(email="sagar@example.com")
        self.assertNotEqual(user.password, self.password)
        self.assertTrue(user.check_password(self.password))
        self.assertFalse(user.is_verified)

    def test_unique_slug_generated_when_usernames_collide_after_slugify(self) -> None:
        u1 = User.objects.create_user(email="a@example.com", username="maya.thapa", password=self.password, terms_accepted=True)
        u2 = User.objects.create_user(email="b@example.com", username="maya_thapa", password=self.password, terms_accepted=True)
        # "maya.thapa" -> "mayathapa", "maya_thapa" -> "maya_thapa"; test another collision with punctuation
        u3 = User.objects.create_user(email="c@example.com", username="maya-thapa", password=self.password, terms_accepted=True)
        u4 = User.objects.create_user(email="d@example.com", username="maya--thapa", password=self.password, terms_accepted=True)
        self.assertEqual(len({u1.slug, u2.slug, u3.slug, u4.slug}), 4)

    def test_register_blocks_admin_privilege_escalation(self) -> None:
        response = self.client.post(
            reverse("auth:api_register"),
            data=json.dumps(
                {
                    "username": "evil_admin",
                    "email": "evil@example.com",
                    "password": self.password,
                    "role": "ADMIN",
                    "terms_accepted": True,
                }
            ),
            content_type="application/json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertFalse(response.json()["success"])
        self.assertFalse(User.objects.filter(email="evil@example.com").exists())

    def test_login_me_refresh_and_logout_lifecycle(self) -> None:
        User.objects.create_user(
            email="himal@example.com",
            username="himal_lodge",
            password=self.password,
            role=UserRole.HOTEL,
            terms_accepted=True,
        )

        login_res = self.client.post(
            reverse("auth:api_login"),
            data=json.dumps({"email": "himal@example.com", "password": self.password}),
            content_type="application/json",
        )
        self.assertEqual(login_res.status_code, 200)
        access_token = login_res.json()["data"]["accessToken"]

        me_res = self.client.get(reverse("auth:api_me"), HTTP_AUTHORIZATION=f"Bearer {access_token}")
        self.assertEqual(me_res.status_code, 200)
        self.assertEqual(me_res.json()["data"]["username"], "himal_lodge")

        refresh_res = self.client.post(reverse("auth:api_refresh"), data="{}", content_type="application/json")
        self.assertEqual(refresh_res.status_code, 200)
        self.assertEqual(RefreshSession.objects.filter(revoked_at__isnull=False).count(), 1)
        self.assertEqual(RefreshSession.objects.filter(revoked_at__isnull=True).count(), 1)

        logout_res = self.client.post(reverse("auth:api_logout"), data="{}", content_type="application/json")
        self.assertEqual(logout_res.status_code, 200)
        self.assertEqual(RefreshSession.objects.filter(revoked_at__isnull=True).count(), 0)

        stale = self.client.post(reverse("auth:api_refresh"), data="{}", content_type="application/json")
        self.assertEqual(stale.status_code, 401)

    def test_unauthenticated_api_me_returns_401(self) -> None:
        res = self.client.get(reverse("auth:api_me"))
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHORIZED")

    def test_rbac_enforces_403_across_roles(self) -> None:
        traveller = User.objects.create_user(
            email="traveller@example.com",
            username="traveller_one",
            password=self.password,
            role=UserRole.TRAVELLER,
            terms_accepted=True,
        )
        self.client.post(
            reverse("auth:api_login"),
            data=json.dumps({"email": traveller.email, "password": self.password}),
            content_type="application/json",
        )

        self.assertEqual(self.client.get(reverse("profiles:traveller_home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("profiles:hotel_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("profiles:guide_dashboard")).status_code, 403)
        self.assertEqual(self.client.get(reverse("profiles:admin_overview")).status_code, 403)

    def test_password_reset_updates_password_and_revokes_sessions(self) -> None:
        user = User.objects.create_user(
            email="resetme@example.com",
            username="reset_user",
            password=self.password,
            role=UserRole.GUIDE,
            terms_accepted=True,
        )
        self.client.post(
            reverse("auth:api_login"),
            data=json.dumps({"email": user.email, "password": self.password}),
            content_type="application/json",
        )

        anon = Client()
        with self.settings(DEBUG=True):
            forgot_res = anon.post(reverse("auth:forgot_password"), data={"email": user.email})
            self.assertEqual(forgot_res.status_code, 200)
            match = re.search(r"/reset-password/([^/]+)/([^/]+)/", forgot_res.content.decode("utf-8"))
            self.assertIsNotNone(match)
            uid, token = match.group(1), match.group(2)

        reset_res = anon.post(
            reverse("auth:reset_password", kwargs={"uid": uid, "token": token}),
            data={"new_password": "NewStrongPass456!", "confirm_password": "NewStrongPass456!"},
        )
        self.assertEqual(reset_res.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password("NewStrongPass456!"))
        self.assertEqual(RefreshSession.objects.filter(user=user, revoked_at__isnull=True).count(), 0)
