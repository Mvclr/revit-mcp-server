# -*- coding: utf-8 -*-
"""Markdown rendering helpers for Revit MCP tool responses."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from .response_contract import is_standard_response


DEFAULT_JSON_LIMIT = 12000
DEFAULT_TABLE_LIMIT = 50
RAW_DATA_HEADING = "## Authoritative Raw Data"


def is_non_text_mcp_content(value: Any) -> bool:
    """Return True for MCP payloads that must bypass text rendering."""
    if isinstance(value, (bytes, bytearray, memoryview)):
        return True
    module_name = value.__class__.__module__
    class_name = value.__class__.__name__
    if module_name.startswith("mcp.") and class_name in (
        "BlobResourceContents",
        "EmbeddedResource",
        "Image",
        "ImageContent",
        "Resource",
        "ResourceContents",
        "ResourceReference",
    ):
        return True
    if hasattr(value, "data") and hasattr(value, "format") and class_name == "Image":
        return True
    return False


def render_response(
    response: Any,
    title: str | None = None,
    summary: str | None = None,
    tables: list[dict[str, Any]] | None = None,
    include_json: str | bool = "auto",
    render_mode: str = "markdown",
) -> Any:
    """Render a Revit MCP response as Markdown while preserving raw details."""
    if is_non_text_mcp_content(response):
        return response
    if render_mode == "legacy":
        return legacy_format_response(response)
    if render_mode != "markdown":
        raise ValueError("Unsupported render_mode: {}".format(render_mode))
    if isinstance(response, str):
        return response
    if not isinstance(response, Mapping):
        return response
    if is_standard_response(response):
        return _render_standard_response(response, title, include_json)
    if _is_error_response(response):
        return render_error(response)

    lines = []
    heading = title or _infer_title(response)
    if heading:
        lines.append("## {}".format(heading))

    summary_lines = _summary_lines(response, summary)
    if summary_lines:
        if lines:
            lines.append("")
        lines.extend(summary_lines)

    for table_spec in tables or _infer_tables(response):
        table_text = render_table(
            table_spec.get("rows", []),
            table_spec.get("columns") or [],
            max_rows=table_spec.get("max_rows", DEFAULT_TABLE_LIMIT),
        )
        if table_text:
            if lines:
                lines.append("")
            if table_spec.get("title"):
                lines.append("### {}".format(table_spec["title"]))
                lines.append("")
            lines.append(table_text)

    if _should_include_json(response, include_json):
        if lines:
            lines.append("")
        lines.append(RAW_DATA_HEADING)
        lines.append("")
        lines.append(render_json_details(response))

    return "\n".join(lines) if lines else "Operation completed successfully"


def render_error(response: Mapping[str, Any], include_traceback: str | bool = "auto") -> str:
    """Render an error response as concise Markdown."""
    lines = ["## Error"]
    status = response.get("status")
    error = response.get("error") or response.get("message") or "Unknown error occurred"
    details = response.get("details")
    if status:
        lines.append("- Status: {}".format(status))
    lines.append("- Error: {}".format(error))
    if details:
        lines.append("- Details: {}".format(details))

    show_traceback = bool(response.get("traceback")) and include_traceback not in (False, "never")
    if show_traceback:
        lines.append("")
        lines.append("### Traceback")
        lines.append("")
        lines.append("```text")
        lines.append(str(response["traceback"]))
        lines.append("```")

    extra = {
        k: v
        for k, v in response.items()
        if k not in {"status", "error", "message", "details", "traceback"}
    }
    if extra:
        lines.append("")
        lines.append(RAW_DATA_HEADING)
        lines.append("")
        lines.append(render_json_details(extra))
    return "\n".join(lines)


def _render_standard_response(
    response: Mapping[str, Any],
    title: str | None,
    include_json: str | bool,
) -> str:
    status = str(response.get("status", "success"))
    message = str(response.get("message") or "Operation completed successfully.")
    data = response.get("data") if isinstance(response.get("data"), Mapping) else {}
    warnings = response.get("warnings") if isinstance(response.get("warnings"), list) else []
    errors = response.get("errors") if isinstance(response.get("errors"), list) else []
    metadata = response.get("metadata") if isinstance(response.get("metadata"), Mapping) else {}

    if status == "error":
        lines = ["## Error", "", message]
    else:
        heading = title or _infer_standard_title(response)
        lines = ["## {}".format(heading), "", message]

    if warnings:
        lines.extend(["", "### Warnings", ""])
        lines.extend("- {}".format(item) for item in warnings)

    if errors:
        lines.extend(["", "### Errors", ""])
        for error in errors:
            if isinstance(error, Mapping):
                code = error.get("code", "unknown_error")
                error_message = error.get("message", "Unknown error")
                lines.append("- {}: {}".format(code, error_message))
            else:
                lines.append("- {}".format(error))

    for table_spec in _infer_standard_tables(data):
        table_text = render_table(
            table_spec.get("rows", []),
            table_spec.get("columns") or [],
            max_rows=table_spec.get("max_rows", DEFAULT_TABLE_LIMIT),
        )
        if table_text:
            lines.extend(["", "### {}".format(table_spec["title"]), "", table_text])

    if metadata.get("source") == "legacy_adapter":
        lines.extend(["", "_Legacy route response normalized by adapter._"])

    if _should_include_standard_json(response, include_json):
        raw = {
            "data": data,
            "warnings": warnings,
            "errors": errors,
            "metadata": metadata,
        }
        lines.extend(["", RAW_DATA_HEADING, "", render_json_details(raw)])

    return "\n".join(lines)


def render_table(
    rows: Sequence[Mapping[str, Any]],
    columns: Sequence[str],
    max_rows: int = DEFAULT_TABLE_LIMIT,
) -> str:
    """Render stable row data as a compact Markdown table."""
    if not rows or not columns:
        return ""
    visible_rows = list(rows[:max_rows])
    table_lines = [
        "| {} |".format(" | ".join(_label(col) for col in columns)),
        "| {} |".format(" | ".join("---" for _ in columns)),
    ]
    for row in visible_rows:
        table_lines.append(
            "| {} |".format(" | ".join(_cell(row.get(col, "")) for col in columns))
        )
    omitted = len(rows) - len(visible_rows)
    if omitted > 0:
        table_lines.append("")
        table_lines.append(
            "_{} more row{} omitted._".format(omitted, "" if omitted == 1 else "s")
        )
    return "\n".join(table_lines)


def render_json_details(data: Any, max_chars: int = DEFAULT_JSON_LIMIT) -> str:
    """Render authoritative raw data as fenced JSON, truncating explicitly."""
    text = json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False, default=str)
    truncated = len(text) > max_chars
    if truncated:
        text = text[:max_chars].rstrip()
    lines = ["```json", text, "```"]
    if truncated:
        lines.append(
            "_Raw data truncated after {} characters. Use a narrower query or pagination for full details._".format(
                max_chars
            )
        )
    return "\n".join(lines)


def legacy_format_response(response: Any) -> Any:
    """Pre-renderer formatting behavior for compatibility."""
    if is_non_text_mcp_content(response):
        return response
    if isinstance(response, dict):
        status = response.get("status", "").lower()
        has_error = bool(response.get("error")) or status in (
            "error",
            "failed",
            "failure",
            "exception",
        )
        if not has_error:
            if "output" in response:
                return response["output"]
            if "message" in response:
                return response["message"]
            if "result" in response:
                return str(response["result"])
            if "data" in response:
                return str(response["data"])
            if status == "active":
                status_parts = ["=== REVIT STATUS ==="]
                status_parts.append("Status: {}".format(response.get("status", "Unknown")))
                status_parts.append("Health: {}".format(response.get("health", "Unknown")))
                if "api_name" in response:
                    status_parts.append("API: {}".format(response["api_name"]))
                if "document_title" in response:
                    status_parts.append("Document: {}".format(response["document_title"]))
                if "revit_available" in response:
                    status_parts.append("Revit Available: {}".format(response["revit_available"]))
                known_fields = {
                    "status",
                    "health",
                    "api_name",
                    "document_title",
                    "revit_available",
                }
                for field in sorted(set(response.keys()) - known_fields):
                    status_parts.append("{}: {}".format(_label(field), response[field]))
                return "\n".join(status_parts)

            data_fields = {
                k: v
                for k, v in response.items()
                if k not in ("status", "health", "success")
            }
            if data_fields:
                return "\n".join(
                    "{}: {}".format(_label(key), data_fields[key])
                    for key in sorted(data_fields)
                )
            return "Operation completed successfully"

        error_msg = response.get("error", "Unknown error occurred")
        traceback_info = response.get("traceback", "")
        details = response.get("details", "")
        status = response.get("status", "unknown")
        error_parts = ["=== ERROR DETAILS ==="]
        error_parts.append("Status: {}".format(status))
        error_parts.append("Error: {}".format(error_msg))
        if details:
            error_parts.append("Details: {}".format(details))
        if traceback_info:
            error_parts.append("\n=== TRACEBACK ===")
            error_parts.append(traceback_info)
        debug_fields = ["code_attempted", "endpoint", "request_data", "response_code"]
        for field in debug_fields:
            if field in response:
                error_parts.append("{}: {}".format(_label(field), response[field]))
        response_keys = set(response.keys()) - {
            "error",
            "traceback",
            "details",
            "status",
            "code_attempted",
            "endpoint",
            "request_data",
            "response_code",
        }
        if response_keys:
            error_parts.append("\n=== ADDITIONAL RESPONSE DATA ===")
            for key in sorted(response_keys):
                error_parts.append("{}: {}".format(key, response[key]))
        return "\n".join(error_parts)
    return str(response)


def _is_error_response(response: Mapping[str, Any]) -> bool:
    status = str(response.get("status", "")).lower()
    return bool(response.get("error")) or status in ("error", "failed", "failure", "exception")


def _infer_title(response: Mapping[str, Any]) -> str:
    if response.get("status") == "active" and "revit_available" in response:
        return "Revit Status"
    if "project_info" in response and "element_summary" in response:
        return "Revit Model Info"
    if "views_by_type" in response:
        return "Revit Views"
    if "view_info" in response:
        return "Current View"
    if "elements" in response and "category_counts" in response:
        return "Current View Elements"
    if "families" in response or "family_types" in response:
        return "Families"
    if "categories" in response:
        return "Family Categories"
    if "parameters" in response:
        return "Category Parameters"
    return "Result"


def _infer_standard_title(response: Mapping[str, Any]) -> str:
    metadata = response.get("metadata") if isinstance(response.get("metadata"), Mapping) else {}
    endpoint = metadata.get("endpoint")
    if endpoint:
        return _label(str(endpoint))
    return "Result"


def _infer_standard_tables(data: Mapping[str, Any]) -> list[dict[str, Any]]:
    tables = []
    items = data.get("items")
    if isinstance(items, list) and items and all(isinstance(row, Mapping) for row in items):
        columns = _stable_columns(items)
        if columns:
            tables.append({"title": "Items", "rows": items, "columns": columns})
    for key in ("created", "deleted", "succeeded", "failed", "skipped"):
        value = data.get(key)
        if isinstance(value, list) and value and all(isinstance(row, Mapping) for row in value):
            columns = _stable_columns(value)
            if columns:
                tables.append({"title": _label(key), "rows": value, "columns": columns})
    item = data.get("item")
    if isinstance(item, Mapping):
        rows = [
            {"field": key, "value": value}
            for key, value in sorted(item.items())
            if not isinstance(value, (Mapping, list, tuple))
        ]
        if rows:
            tables.append({"title": "Item", "rows": rows, "columns": ["field", "value"]})
    return tables


def _should_include_standard_json(response: Mapping[str, Any], include_json: str | bool) -> bool:
    if include_json is True:
        return True
    if include_json is False:
        return False
    if include_json != "auto":
        raise ValueError("include_json must be True, False, or 'auto'")
    status = response.get("status")
    data = response.get("data") if isinstance(response.get("data"), Mapping) else {}
    warnings = response.get("warnings") if isinstance(response.get("warnings"), list) else []
    errors = response.get("errors") if isinstance(response.get("errors"), list) else []
    metadata = response.get("metadata") if isinstance(response.get("metadata"), Mapping) else {}
    return bool(data or warnings or errors or status != "success" or metadata.get("source") == "legacy_adapter")


def _summary_lines(response: Mapping[str, Any], summary: str | None = None) -> list[str]:
    if summary:
        return [summary]
    if "message" in response:
        return [str(response["message"])]
    lines = []
    for key in (
        "document_title",
        "total_elements",
        "total_exportable_views",
        "total_families",
        "total_categories",
        "total_levels",
    ):
        if key in response:
            lines.append("- {}: {}".format(_label(key), response[key]))
    if "project_info" in response and isinstance(response["project_info"], Mapping):
        name = response["project_info"].get("name") or response["project_info"].get("file_name")
        if name:
            lines.append("- Project: {}".format(name))
    if "element_summary" in response and isinstance(response["element_summary"], Mapping):
        total = response["element_summary"].get("total_elements")
        if total is not None:
            lines.append("- Total Elements: {}".format(total))
    if "status" in response and "health" in response:
        lines.append("- Status: {}".format(response.get("status")))
        lines.append("- Health: {}".format(response.get("health")))
    return lines


def _infer_tables(response: Mapping[str, Any]) -> list[dict[str, Any]]:
    tables = []
    if isinstance(response.get("views_by_type"), Mapping):
        rows = [
            {"type": key, "count": len(value), "views": ", ".join(map(str, value[:5]))}
            for key, value in sorted(response["views_by_type"].items())
            if isinstance(value, list)
        ]
        tables.append({"title": "View Types", "rows": rows, "columns": ["type", "count", "views"]})
    if isinstance(response.get("category_counts"), Mapping):
        rows = [
            {"category": key, "count": value}
            for key, value in sorted(response["category_counts"].items())
        ]
        tables.append({"title": "Categories", "rows": rows, "columns": ["category", "count"]})
    if isinstance(response.get("view_info"), Mapping):
        rows = [{"field": key, "value": value} for key, value in sorted(response["view_info"].items())]
        tables.append({"title": "View Info", "rows": rows, "columns": ["field", "value"]})
    if isinstance(response.get("element_summary"), Mapping):
        by_category = response["element_summary"].get("by_category")
        if isinstance(by_category, Mapping):
            rows = [
                {"category": key, "count": value}
                for key, value in sorted(by_category.items())
            ]
            tables.append({"title": "Element Summary", "rows": rows, "columns": ["category", "count"]})
    for key in ("levels", "families", "family_types", "categories", "parameters"):
        value = response.get(key)
        if isinstance(value, list) and value and all(isinstance(row, Mapping) for row in value):
            columns = _stable_columns(value)
            if columns:
                tables.append({"title": _label(key), "rows": value, "columns": columns})
    return tables


def _should_include_json(response: Mapping[str, Any], include_json: str | bool) -> bool:
    if include_json is True:
        return True
    if include_json is False:
        return False
    if include_json != "auto":
        raise ValueError("include_json must be True, False, or 'auto'")
    if not response:
        return False
    if any(_is_authoritative_key(key) for key in response.keys()):
        return True
    if any(isinstance(value, (Mapping, list, tuple)) for value in response.values()):
        return True
    return len(response) > 3


def _is_authoritative_key(key: str) -> bool:
    lowered = key.lower()
    return (
        lowered == "id"
        or lowered.endswith("_id")
        or "element_id" in lowered
        or lowered in ("created", "failed", "skipped", "warnings", "file_path", "path")
        or lowered.endswith("_ids")
        or lowered.endswith("_mm")
        or lowered.endswith("_count")
        or lowered.startswith("total_")
    )


def _stable_columns(rows: Sequence[Mapping[str, Any]]) -> list[str]:
    columns = [
        key
        for key, value in rows[0].items()
        if not isinstance(value, (Mapping, list, tuple))
    ]
    return columns[:6]


def _label(key: str) -> str:
    return str(key).replace("_", " ").title()


def _cell(value: Any) -> str:
    if isinstance(value, (Mapping, list, tuple)):
        value = json.dumps(value, ensure_ascii=False, default=str)
    return str(value).replace("|", "\\|").replace("\n", " ")
