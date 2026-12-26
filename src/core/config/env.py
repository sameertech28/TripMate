"""Startup environment validation and database URL parsing."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, unquote, urlparse

from decouple import Config, RepositoryEnv
from django.core.exceptions import ImproperlyConfigured

# Repository root directory (a:\TripMate)
BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
SRC_DIR = BASE_DIR / "src"


@dataclass(frozen=True)
class EnvConfig:
    django_env: str
    debug: bool
    secret_key: str
    allowed_hosts: list[str]
    csrf_trusted_origins: list[str]
    database_url: str
    jwt_access_secret: str
    jwt_refresh_secret: str
    access_token_ttl_minutes: int
    refresh_token_ttl_days: int
    cookie_secure: bool


def _load_file_config() -> Config | None:
    env_file = BASE_DIR / ".env"
    if env_file.exists():
        return Config(RepositoryEnv(str(env_file)))
    return None


def _get_raw(key: str, file_config: Config | None, default: str | None = None) -> str | None:
    if key in os.environ and os.environ[key] != "":
        return os.environ[key]

    if file_config is not None:
        try:
            value = file_config(key)
            return str(value)
        except Exception:
            pass

    return default


def _split_csv(raw_value: str) -> list[str]:
    items: list[str] = []
    for part in raw_value.split(","):
        cleaned = part.strip()
        if cleaned:
            items.append(cleaned)
    return items


def _parse_bool(value: str | None, name: str, default: bool) -> bool:
    if value is None:
        return default

    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False

    raise ImproperlyConfigured(f"{name} must be a boolean, got '{value}'.")


def _parse_positive_int(value: str | None, name: str, default: int) -> int:
    if value is None:
        return default

    try:
        parsed = int(value)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be an integer, got '{value}'.") from exc

    if parsed <= 0:
        raise ImproperlyConfigured(f"{name} must be greater than 0.")
    return parsed


def _require_secret(value: str | None, name: str, min_length: int = 32) -> str:
    if not value:
        raise ImproperlyConfigured(f"{name} is required and cannot be empty.")

    cleaned = value.strip()
    if len(cleaned) < min_length:
        raise ImproperlyConfigured(f"{name} must be at least {min_length} characters long.")
    return cleaned


def load_env_config() -> EnvConfig:
    file_config = _load_file_config()

    raw_env = _get_raw("DJANGO_ENV", file_config, "development")
    django_env = (raw_env or "development").strip()

    debug = _parse_bool(_get_raw("DEBUG", file_config, None), "DEBUG", default=False)
    secret_key = _require_secret(_get_raw("SECRET_KEY", file_config, None), "SECRET_KEY")

    raw_hosts = _get_raw("ALLOWED_HOSTS", file_config, "localhost,127.0.0.1") or ""
    allowed_hosts = _split_csv(raw_hosts)
    render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
    if render_host and render_host not in allowed_hosts:
        allowed_hosts.append(render_host)
    if not allowed_hosts:
        raise ImproperlyConfigured("ALLOWED_HOSTS must contain at least one host.")

    raw_origins = _get_raw("CSRF_TRUSTED_ORIGINS", file_config, "") or ""
    csrf_trusted_origins = _split_csv(raw_origins)
    render_url = os.environ.get("RENDER_EXTERNAL_URL", "").strip()
    if render_url and render_url not in csrf_trusted_origins:
        csrf_trusted_origins.append(render_url)

    raw_db_url = _get_raw("DATABASE_URL", file_config, "") or ""
    database_url = raw_db_url.strip()
    if not database_url:
        raise ImproperlyConfigured("DATABASE_URL is required.")

    jwt_access_secret = _require_secret(
        _get_raw("JWT_ACCESS_SECRET", file_config, None),
        "JWT_ACCESS_SECRET",
    )
    jwt_refresh_secret = _require_secret(
        _get_raw("JWT_REFRESH_SECRET", file_config, None),
        "JWT_REFRESH_SECRET",
    )

    access_ttl = _parse_positive_int(
        _get_raw("ACCESS_TOKEN_TTL_MINUTES", file_config, None),
        "ACCESS_TOKEN_TTL_MINUTES",
        15,
    )
    refresh_ttl = _parse_positive_int(
        _get_raw("REFRESH_TOKEN_TTL_DAYS", file_config, None),
        "REFRESH_TOKEN_TTL_DAYS",
        7,
    )
    cookie_secure = _parse_bool(
        _get_raw("COOKIE_SECURE", file_config, None),
        "COOKIE_SECURE",
        default=not debug,
    )

    return EnvConfig(
        django_env=django_env,
        debug=debug,
        secret_key=secret_key,
        allowed_hosts=allowed_hosts,
        csrf_trusted_origins=csrf_trusted_origins,
        database_url=database_url,
        jwt_access_secret=jwt_access_secret,
        jwt_refresh_secret=jwt_refresh_secret,
        access_token_ttl_minutes=access_ttl,
        refresh_token_ttl_days=refresh_ttl,
        cookie_secure=cookie_secure,
    )


def parse_database_url(database_url: str, base_dir: Path) -> dict[str, Any]:
    parsed = urlparse(database_url)
    scheme = parsed.scheme.lower()

    if scheme in {"postgres", "postgresql"}:
        db_name = parsed.path.lstrip("/")
        if not db_name:
            raise ImproperlyConfigured("PostgreSQL DATABASE_URL must include a database name.")

        config: dict[str, Any] = {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(db_name),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or 5432),
            "CONN_MAX_AGE": 600,
        }

        query_options = dict(parse_qsl(parsed.query))
        if query_options:
            config["OPTIONS"] = query_options

        return config

    if scheme == "sqlite":
        db_path = parsed.path
        if not db_path or db_path == "/":
            raise ImproperlyConfigured("SQLite DATABASE_URL must specify a file path.")

        if db_path.startswith("/") and not os.path.isabs(db_path):
            db_path = db_path.lstrip("/")

        resolved_path = Path(db_path)
        if not resolved_path.is_absolute():
            resolved_path = base_dir / db_path.lstrip("/")

        return {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": str(resolved_path),
        }

    raise ImproperlyConfigured(f"Unsupported DATABASE_URL scheme '{parsed.scheme}'.")


env = load_env_config()
