"""Standard API response envelopes across all TripMate endpoints."""

from __future__ import annotations

from dataclasses import asdict, dataclass, is_dataclass
import json
from typing import Any, Generic, TypeVar

from django.http import HttpRequest, JsonResponse

T = TypeVar("T")


@dataclass(frozen=True)
class ApiError:
    code: str
    details: Any = None


@dataclass(frozen=True)
class ApiResponse(Generic[T]):
    success: bool
    status_code: int
    data: T | None = None
    message: str | None = None
    error: ApiError | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "success": self.success,
            "statusCode": self.status_code,
            "data": _serialize_value(self.data),
        }

        if self.message is not None:
            payload["message"] = self.message

        if self.error is not None:
            error_dict: dict[str, Any] = {"code": self.error.code}
            if self.error.details is not None:
                error_dict["details"] = _serialize_value(self.error.details)
            payload["error"] = error_dict

        return payload


def _serialize_value(value: Any) -> Any:
    """Convert dataclasses, lists, and dicts into JSON-safe primitives."""
    if value is None:
        return None

    if is_dataclass(value) and not isinstance(value, type):
        raw_dict = asdict(value)
        result: dict[str, Any] = {}
        for key, item in raw_dict.items():
            result[key] = _serialize_value(item)
        return result

    if isinstance(value, list):
        items: list[Any] = []
        for item in value:
            items.append(_serialize_value(item))
        return items

    if isinstance(value, dict):
        mapped: dict[str, Any] = {}
        for key, item in value.items():
            mapped[str(key)] = _serialize_value(item)
        return mapped

    return value


def json_ok(data: T, message: str | None = None, status_code: int = 200) -> JsonResponse:
    envelope = ApiResponse[T](
        success=True,
        status_code=status_code,
        data=data,
        message=message,
    )
    payload = envelope.to_dict()
    return JsonResponse(payload, status=status_code)


def json_error(
    code: str,
    message: str,
    status_code: int,
    details: Any = None,
) -> JsonResponse:
    error_obj = ApiError(code=code, details=details)
    envelope: ApiResponse[None] = ApiResponse(
        success=False,
        status_code=status_code,
        data=None,
        message=message,
        error=error_obj,
    )
    payload = envelope.to_dict()
    return JsonResponse(payload, status=status_code)


def parse_json_body(request: HttpRequest) -> dict[str, Any]:
    if not request.body:
        return {}
    try:
        parsed = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    if isinstance(parsed, dict):
        return parsed
    return {}


def extract_field_errors(exc: Exception) -> dict[str, str]:
    details = getattr(exc, "details", None)
    if not isinstance(details, dict):
        return {}
    raw_fields = details.get("fields")
    if not isinstance(raw_fields, dict):
        return {}
    cleaned: dict[str, str] = {}
    for key, value in raw_fields.items():
        cleaned[str(key)] = str(value)
    return cleaned
