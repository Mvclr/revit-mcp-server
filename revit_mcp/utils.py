# -*- coding: utf-8 -*-
from pyrevit import DB, routes
import traceback
import logging

logger = logging.getLogger(__name__)

RESPONSE_SCHEMA_VERSION = "1.0"
RESPONSE_SOURCE_NATIVE = "native_route"


def _as_dict(value):
    if isinstance(value, dict):
        return value
    if value is None:
        return {}
    return {"value": value}


def _as_warning_list(warnings):
    if warnings is None:
        return []
    if isinstance(warnings, list):
        return [str(item) for item in warnings]
    return [str(warnings)]


def _as_error_list(errors):
    if errors is None:
        return []
    if isinstance(errors, list):
        return [item if isinstance(item, dict) else _error_object(str(item)) for item in errors]
    return [errors if isinstance(errors, dict) else _error_object(str(errors))]


def _metadata(metadata, http_status):
    result = {}
    if isinstance(metadata, dict):
        result.update(metadata)
    result["schema_version"] = RESPONSE_SCHEMA_VERSION
    result.setdefault("source", RESPONSE_SOURCE_NATIVE)
    result["http_status"] = http_status
    return result


def _error_object(message, code="unknown_error", details=None, traceback_text=None,
                  recoverable=False, source="revit_api"):
    error = {
        "code": code or "unknown_error",
        "message": str(message),
        "details": _as_dict(details),
        "recoverable": bool(recoverable),
        "source": source,
    }
    if traceback_text:
        error["traceback"] = str(traceback_text)
    return error


def _is_standard_response(data):
    if not isinstance(data, dict):
        return False
    required = set(["status", "message", "data", "warnings", "errors", "metadata"])
    if not required.issubset(set(data.keys())):
        return False
    metadata = data.get("metadata")
    return isinstance(metadata, dict) and metadata.get("schema_version") == RESPONSE_SCHEMA_VERSION


def make_success(data=None, message="Operation completed successfully.",
                 warnings=None, metadata=None, http_status=200):
    data_dict = _as_dict(data)
    status = str(data_dict.get("status", "")).lower()
    if "error" in data_dict or status in ("error", "failed", "failure", "exception", "unhealthy") or http_status >= 400:
        error_message = data_dict.get("error") or data_dict.get("message") or message
        details = dict(data_dict)
        details.pop("error", None)
        details.pop("message", None)
        traceback_text = details.pop("traceback", None)
        return make_error(
            error_message,
            code=data_dict.get("code") or _default_error_code(http_status),
            details=details,
            metadata=metadata,
            traceback=traceback_text,
            recoverable=http_status in (400, 404, 409, 503),
            http_status=http_status,
        )
    if status == "warning" or _has_partial_result(data_dict):
        return make_warning(
            data_dict.get("message") or message,
            data=data_dict,
            warnings=warnings or data_dict.get("warnings") or _default_partial_warnings(data_dict),
            errors=_errors_from_failed_items(data_dict),
            metadata=metadata,
            http_status=http_status,
        )
    return routes.make_response(data={
        "status": "success",
        "message": str(message or "Operation completed successfully."),
        "data": _native_data(data_dict),
        "warnings": _as_warning_list(warnings),
        "errors": [],
        "metadata": _metadata(metadata, http_status),
    }, status=http_status)


def make_warning(message, data=None, warnings=None, errors=None, metadata=None,
                 http_status=200):
    data_dict = _as_dict(data)
    return routes.make_response(data={
        "status": "warning",
        "message": str(message),
        "data": _native_data(data_dict),
        "warnings": _as_warning_list(warnings),
        "errors": _as_error_list(errors),
        "metadata": _metadata(metadata, http_status),
    }, status=http_status)


def make_error(message, code="unknown_error", details=None, errors=None,
               metadata=None, traceback=None, recoverable=False, http_status=500):
    error_items = _as_error_list(errors)
    if not error_items:
        error_items = [_error_object(
            message,
            code=code,
            details=details,
            traceback_text=traceback,
            recoverable=recoverable,
        )]
    return routes.make_response(data={
        "status": "error",
        "message": str(message),
        "data": {},
        "warnings": [],
        "errors": error_items,
        "metadata": _metadata(metadata, http_status),
    }, status=http_status)


def _default_error_code(http_status):
    if http_status == 400:
        return "missing_required_field"
    if http_status == 404:
        return "element_not_found"
    if http_status == 503:
        return "no_active_document"
    return "route_exception"


def _has_partial_result(data):
    failed = data.get("failed") or data.get("fields_not_found") or data.get("properties_failed")
    skipped = data.get("skipped")
    failed_count = data.get("failed_count") or 0
    skipped_count = data.get("skipped_count") or 0
    try:
        failed_count = int(failed_count)
    except Exception:
        failed_count = 0
    try:
        skipped_count = int(skipped_count)
    except Exception:
        skipped_count = 0
    return bool(failed or skipped or failed_count > 0 or skipped_count > 0)


def _default_partial_warnings(data):
    warnings = []
    if data.get("failed") or data.get("failed_count"):
        warnings.append("Some requested operations failed.")
    if data.get("skipped") or data.get("skipped_count"):
        warnings.append("Some requested operations were skipped.")
    if data.get("fields_not_found"):
        warnings.append("Some requested fields were not found.")
    if data.get("properties_failed"):
        warnings.append("Some requested properties could not be set.")
    return warnings


def _errors_from_failed_items(data):
    errors = []
    failed = data.get("failed")
    if isinstance(failed, list):
        for item in failed:
            if isinstance(item, dict):
                errors.append({
                    "code": item.get("code") or "item_failed",
                    "message": item.get("reason") or item.get("message") or "Item failed.",
                    "details": item,
                    "recoverable": True,
                    "source": "revit_api",
                })
    return errors


def _native_data(data):
    result = dict(data)
    result.pop("status", None)
    result.pop("message", None)
    result.pop("warnings", None)
    if "count" in result and "created" in result and "created_count" not in result:
        result["created_count"] = result.pop("count")
    if "deleted_ids" in result and "deleted" not in result:
        result["deleted"] = [
            {
                "input": {"element_id": element_id},
                "ref": {"element_id": element_id},
                "status": "succeeded",
                "message": "Element deleted.",
            }
            for element_id in result["deleted_ids"]
        ]
    if "deleted_count" not in result and "deleted" in result:
        try:
            result["deleted_count"] = len(result["deleted"])
        except Exception:
            pass
    if "created_count" not in result and "created" in result:
        try:
            result["created_count"] = len(result["created"])
        except Exception:
            pass
    if _looks_like_batch(result):
        result.setdefault("requested_count", _requested_count(result))
        result.setdefault("succeeded_count", _succeeded_count(result))
        result.setdefault("failed_count", _count_list(result.get("failed")))
        result.setdefault("skipped_count", _count_list(result.get("skipped")))
        result.setdefault("succeeded", result.get("created") or result.get("deleted") or [])
        result.setdefault("failed", [])
        result.setdefault("skipped", [])
    return result


def _looks_like_batch(data):
    return any(key in data for key in (
        "created",
        "deleted",
        "succeeded",
        "failed",
        "skipped",
        "requested_count",
        "failed_count",
        "skipped_count",
    ))


def _count_list(value):
    if isinstance(value, list):
        return len(value)
    return 0


def _succeeded_count(data):
    for key in ("succeeded", "created", "deleted"):
        if isinstance(data.get(key), list):
            return len(data[key])
    return 0


def _requested_count(data):
    return _succeeded_count(data) + _count_list(data.get("failed")) + _count_list(data.get("skipped"))


def normalize_response_data(data, http_status=200, metadata=None):
    if _is_standard_response(data):
        normalized = dict(data)
        normalized["metadata"] = _metadata(normalized.get("metadata"), http_status)
        return normalized

    metadata = _metadata(metadata, http_status)
    data_dict = _as_dict(data)
    has_error = "error" in data_dict or str(data_dict.get("status", "")).lower() in (
        "error",
        "failed",
        "failure",
        "exception",
        "unhealthy",
    )
    if has_error or http_status >= 400:
        message = data_dict.get("error") or data_dict.get("message") or "Request failed."
        traceback_text = data_dict.get("traceback")
        details = dict(data_dict)
        details.pop("error", None)
        details.pop("message", None)
        details.pop("traceback", None)
        return {
            "status": "error",
            "message": str(message),
            "data": {},
            "warnings": [],
            "errors": [_error_object(
                message,
                code=data_dict.get("code") or "route_error",
                details=details,
                traceback_text=traceback_text,
                recoverable=http_status in (400, 404, 409, 503),
            )],
            "metadata": metadata,
        }

    message = data_dict.get("message") or "Operation completed successfully."
    warnings = data_dict.get("warnings")
    payload = dict(data_dict)
    payload.pop("status", None)
    payload.pop("message", None)
    payload.pop("warnings", None)
    return {
        "status": "success",
        "message": str(message),
        "data": payload,
        "warnings": _as_warning_list(warnings),
        "errors": [],
        "metadata": metadata,
    }


def make_response(data=None, status=200):
    """Compatibility wrapper that standardizes existing route response payloads."""
    normalized = normalize_response_data(data, http_status=status, metadata={
        "source": "legacy_adapter",
        "legacy_shape": True,
        "migration_notice": "Route returned legacy response shape.",
    })
    return routes.make_response(data=normalized, status=status)


class _FailureSwallower(DB.IFailuresPreprocessor):
    """Resolve Revit failures during a transaction without ever showing a modal
    dialog. Warnings are deleted (the operation proceeds); if any error-severity
    failure is present, the transaction is rolled back. Either way the headless
    Routes server keeps running instead of hanging on a dialog."""

    def PreprocessFailures(self, failuresAccessor):
        try:
            # Delete all warnings so they don't block (operation continues).
            failuresAccessor.DeleteAllWarnings()
            # If any genuine errors remain, roll back rather than go modal.
            for f in failuresAccessor.GetFailureMessages():
                if f.GetSeverity() == DB.FailureSeverity.Error:
                    return DB.FailureProcessingResult.ProceedWithRollBack
        except Exception:
            pass
        return DB.FailureProcessingResult.Continue


def suppress_warnings(transaction):
    """Configure a transaction so Revit failures never block on a modal dialog.

    Essential for unattended/headless operation: without this, a routine Revit
    warning (e.g. overlapping walls) OR an error (e.g. "Can't cut instance out
    of Wall") pops a modal dialog that blocks the Routes server indefinitely —
    every later request then times out until a human clicks the dialog.

    Warnings are auto-deleted (operation proceeds); errors roll the transaction
    back cleanly. Call right after transaction.Start(). Best-effort — never raises.
    """
    try:
        opts = transaction.GetFailureHandlingOptions()
        opts.SetForcedModalHandling(False)
        opts.SetClearAfterRollback(True)
        opts.SetFailuresPreprocessor(_FailureSwallower())
        transaction.SetFailureHandlingOptions(opts)
    except Exception:
        pass


def normalize_string(text):
    """Safely normalize string values to ASCII-safe output."""
    if text is None:
        return "Unnamed"
    try:
        return str(text).strip().encode('ascii', 'replace').decode('ascii')
    except Exception:
        return "Unnamed"


def sanitize_string(text):
    """Sanitize a string to be ASCII-safe for JSON serialization."""
    if text is None:
        return "Unnamed"
    try:
        return str(text).encode('ascii', 'replace').decode('ascii')
    except Exception:
        return "Unnamed"


def get_element_name(element):
    """
    Get the name of a Revit element.
    Useful for both FamilySymbol and other elements.
    Returns ASCII-safe string for JSON serialization.
    """
    try:
        name = element.Name
    except AttributeError:
        name = DB.Element.Name.__get__(element)
    return sanitize_string(name)


def get_element_id_value(element_or_id):
    """
    Extract an integer element ID from an Element or ElementId.
    Accepts both a full Revit Element and a raw ElementId (duck typing).
    Compatible with Revit 2024, 2025, 2026, and 2027.
    Returns a plain Python int for JSON serialization.
    Raises ValueError if the ID cannot be extracted or input is None.
    """
    if element_or_id is None:
        raise ValueError("Cannot extract ElementId from None")
    try:
        eid = element_or_id.Id if hasattr(element_or_id, "Id") else element_or_id
    except Exception:
        raise ValueError("Cannot extract ElementId from input: {}".format(
            type(element_or_id).__name__))
    try:
        return int(eid.Value)
    except (AttributeError, TypeError):
        pass
    try:
        return int(eid.IntegerValue)
    except (AttributeError, TypeError):
        raise ValueError("Cannot read ID value from: {}".format(
            type(element_or_id).__name__))


def make_element_id(id_value):
    """
    Create a DB.ElementId from an integer value.
    Compatible with Revit 2024, 2025, 2026, and 2027.
    Tries System.Int64 constructor first (2024+), falls back to int.
    Raises ValueError if the ElementId cannot be created or input is invalid.
    """
    if id_value is None:
        raise ValueError("Cannot create ElementId from None")
    try:
        int_val = int(id_value)
    except (TypeError, ValueError):
        raise ValueError("Cannot create ElementId from {}: not a valid integer".format(
            repr(id_value)))
    try:
        import System
        return DB.ElementId(System.Int64(int_val))
    except (TypeError, OverflowError, ImportError):
        pass
    try:
        return DB.ElementId(int_val)
    except Exception as e:
        raise ValueError("Cannot create ElementId from {}: {}".format(
            id_value, str(e)))


def find_family_symbol_safely(doc, target_family_name, target_type_name=None):
    """
    Safely find a family symbol by name.
    Uses get_element_name() for consistent string handling in IronPython.
    """
    try:
        collector = DB.FilteredElementCollector(doc).OfClass(DB.FamilySymbol)

        for symbol in collector:
            try:
                fam_name = sanitize_string(symbol.Family.Name)
            except Exception:
                continue
            if fam_name == target_family_name:
                if not target_type_name or get_element_name(symbol) == target_type_name:
                    return symbol
        return None
    except Exception as e:
        logger.error("Error finding family symbol: %s", str(e))
        return None
