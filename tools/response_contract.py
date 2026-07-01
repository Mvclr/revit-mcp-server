# -*- coding: utf-8 -*-
"""Response contract normalization for Revit route payloads."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


SCHEMA_VERSION = "1.0"
ENVELOPE_KEYS = {"status", "message", "data", "warnings", "errors", "metadata"}


def is_standard_response(value: Any) -> bool:
    if not isinstance(value, Mapping):
        return False
    if not ENVELOPE_KEYS.issubset(value.keys()):
        return False
    metadata = value.get("metadata")
    return isinstance(metadata, Mapping) and metadata.get("schema_version") == SCHEMA_VERSION


def normalize_response(
    value: Any,
    *,
    endpoint: str | None = None,
    http_status: int | None = None,
) -> Any:
    """Normalize JSON/string route responses into the standard response envelope."""
    if is_standard_response(value):
        result = dict(value)
        result["metadata"] = _metadata(
            result.get("metadata"),
            endpoint=endpoint,
            http_status=http_status,
            source=result.get("metadata", {}).get("source", "native_route"),
        )
        return result

    if isinstance(value, str):
        parsed_status = _http_status_from_error_string(value)
        status_code = http_status or parsed_status or 500
        return _error_envelope(
            value,
            code="http_error" if parsed_status else "request_error",
            endpoint=endpoint,
            http_status=status_code,
            details={"raw_response": value},
        )

    if not isinstance(value, Mapping):
        return value

    status_code = http_status or 200
    data = dict(value)
    has_error = bool(data.get("error")) or str(data.get("status", "")).lower() in {
        "error",
        "failed",
        "failure",
        "exception",
        "unhealthy",
    }
    if has_error or status_code >= 400:
        message = str(data.get("error") or data.get("message") or "Request failed.")
        details = dict(data)
        details.pop("error", None)
        details.pop("message", None)
        traceback_text = details.pop("traceback", None)
        error = _error_object(
            message,
            code=str(data.get("code") or "route_error"),
            details=details,
            recoverable=status_code in {400, 404, 409, 503},
        )
        if traceback_text:
            error["traceback"] = str(traceback_text)
        return _envelope(
            "error",
            message,
            {},
            [],
            [error],
            endpoint=endpoint,
            http_status=status_code,
        )

    message = str(data.get("message") or "Operation completed successfully.")
    warnings = _warning_list(data.get("warnings"))
    payload = dict(data)
    for key in ("status", "message", "warnings"):
        payload.pop(key, None)
    return _envelope(
        "success",
        message,
        payload,
        warnings,
        [],
        endpoint=endpoint,
        http_status=status_code,
    )


def _envelope(
    status: str,
    message: str,
    data: Mapping[str, Any] | None,
    warnings: list[str],
    errors: list[dict[str, Any]],
    *,
    endpoint: str | None,
    http_status: int | None,
) -> dict[str, Any]:
    return {
        "status": status,
        "message": message,
        "data": dict(data or {}),
        "warnings": warnings,
        "errors": errors,
        "metadata": _metadata(
            None,
            endpoint=endpoint,
            http_status=http_status,
            source="legacy_adapter",
            legacy_shape=True,
        ),
    }


def _error_envelope(
    message: str,
    *,
    code: str,
    endpoint: str | None,
    http_status: int | None,
    details: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    return _envelope(
        "error",
        str(message),
        {},
        [],
        [_error_object(str(message), code=code, details=details, recoverable=True)],
        endpoint=endpoint,
        http_status=http_status,
    )


def _metadata(
    metadata: Mapping[str, Any] | None,
    *,
    endpoint: str | None,
    http_status: int | None,
    source: str,
    legacy_shape: bool = False,
) -> dict[str, Any]:
    result = dict(metadata or {})
    result["schema_version"] = SCHEMA_VERSION
    result.setdefault("source", source)
    if endpoint:
        result.setdefault("endpoint", endpoint.strip("/").replace("/", "_"))
    if http_status is not None:
        result["http_status"] = http_status
    if legacy_shape:
        result["legacy_shape"] = True
        result["migration_notice"] = "Route returned legacy response shape."
    return result


def _error_object(
    message: str,
    *,
    code: str,
    details: Mapping[str, Any] | None = None,
    recoverable: bool = False,
) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
        "details": dict(details or {}),
        "recoverable": recoverable,
        "source": "revit_api",
    }


def _warning_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, list):
        return [str(item) for item in value]
    return [str(value)]


def _http_status_from_error_string(value: str) -> int | None:
    match = re.match(r"Error:\s*(\d+)\s*-", value)
    if not match:
        return None
    return int(match.group(1))
