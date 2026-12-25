"""Hashing helpers for passwords and refresh tokens."""

from __future__ import annotations

import hashlib

from django.contrib.auth.hashers import check_password, make_password


def hash_password(raw_password: str) -> str:
    return make_password(raw_password)


def verify_password(raw_password: str, encoded_password: str) -> bool:
    return check_password(raw_password, encoded_password)


def hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
