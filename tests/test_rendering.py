import json
import re
import unittest

from mcp.server.fastmcp import Image
from mcp.types import BlobResourceContents

from tools.rendering import (
    RAW_DATA_HEADING,
    is_non_text_mcp_content,
    render_error,
    render_json_details,
    render_response,
    render_table,
)
from tools.utils import format_response


def extract_raw_json(markdown):
    match = re.search(r"```json\n(.*?)\n```", markdown, re.S)
    if not match:
        raise AssertionError("No fenced JSON block found:\n{}".format(markdown))
    return json.loads(match.group(1))


class RenderingTests(unittest.TestCase):
    def test_message_response_preserves_ids_and_details(self):
        response = {
            "status": "success",
            "message": "Created sheet A101",
            "created": {"id": 123, "sheet_number": "A101"},
            "warnings": ["Title block was auto-selected"],
        }

        rendered = render_response(response)

        self.assertIn("Created sheet A101", rendered)
        raw = extract_raw_json(rendered)
        self.assertEqual(raw["created"]["id"], 123)
        self.assertEqual(raw["created"]["sheet_number"], "A101")
        self.assertEqual(raw["warnings"], ["Title block was auto-selected"])

    def test_include_json_auto_includes_nested_data(self):
        response = {"project_info": {"name": "HQ"}, "element_summary": {"total_elements": 7}}

        rendered = render_response(response, include_json="auto")

        self.assertIn(RAW_DATA_HEADING, rendered)
        raw = extract_raw_json(rendered)
        self.assertEqual(raw, response)

    def test_include_json_auto_omits_tiny_fully_represented_data(self):
        response = {"status": "active", "health": "healthy"}

        rendered = render_response(response, include_json="auto")

        self.assertIn("- Status: active", rendered)
        self.assertIn("- Health: healthy", rendered)
        self.assertNotIn(RAW_DATA_HEADING, rendered)

    def test_no_fields_are_lost_from_authoritative_json(self):
        response = {
            "element_id": 42,
            "name": "Wall 1",
            "file_path": "C:\\Models\\A.rvt",
            "counts": {"doors": 2},
            "skipped": [{"id": 5, "reason": "Pinned"}],
        }

        raw = extract_raw_json(render_response(response))

        self.assertEqual(raw, response)

    def test_table_rendering_truncates_with_notice(self):
        rows = [{"id": i, "name": "Item {}".format(i)} for i in range(3)]

        rendered = render_table(rows, ["id", "name"], max_rows=2)

        self.assertIn("| Id | Name |", rendered)
        self.assertIn("| 0 | Item 0 |", rendered)
        self.assertIn("_1 more row omitted._", rendered)
        self.assertNotIn("Item 2 |", rendered)

    def test_oversized_json_truncates_with_notice(self):
        rendered = render_json_details({"text": "x" * 50}, max_chars=20)

        self.assertIn("```json", rendered)
        self.assertIn("Raw data truncated after 20 characters", rendered)

    def test_error_response_renders_predictably(self):
        rendered = render_error(
            {"status": "failed", "error": "No active document", "traceback": "stack"}
        )

        self.assertIn("## Error", rendered)
        self.assertIn("- Status: failed", rendered)
        self.assertIn("- Error: No active document", rendered)
        self.assertIn("### Traceback", rendered)

    def test_legacy_mode_preserves_current_message_behavior(self):
        response = {"status": "success", "message": "Done", "created": {"id": 1}}

        self.assertEqual(format_response(response, render_mode="legacy"), "Done")

    def test_non_text_mcp_content_bypasses_rendering(self):
        image = Image(data=b"abc", format="png")
        blob = BlobResourceContents(
            uri="file:///tmp/export.bin",
            mimeType="application/octet-stream",
            blob="YWJj",
        )
        sentinel = object()

        self.assertTrue(is_non_text_mcp_content(image))
        self.assertTrue(is_non_text_mcp_content(blob))
        self.assertIs(render_response(image), image)
        self.assertIs(render_response(blob), blob)
        self.assertIs(format_response(image), image)
        self.assertIs(render_response(b"bytes"), b"bytes")
        self.assertIs(render_response(sentinel), sentinel)

    def test_standard_envelope_renders_data_as_authoritative_json(self):
        response = {
            "status": "success",
            "message": "Found 1 level.",
            "data": {
                "items": [{"element_id": 1, "name": "Level 1"}],
                "count": 1,
                "total_count": 1,
                "truncated": False,
            },
            "warnings": [],
            "errors": [],
            "metadata": {
                "schema_version": "1.0",
                "endpoint": "list_levels",
                "source": "native_route",
                "http_status": 200,
            },
        }

        rendered = render_response(response)

        self.assertIn("## List Levels", rendered)
        self.assertIn("Found 1 level.", rendered)
        raw = extract_raw_json(rendered)
        self.assertEqual(raw["data"]["items"][0]["element_id"], 1)
        self.assertEqual(raw["metadata"]["source"], "native_route")

    def test_standard_warning_envelope_renders_warnings(self):
        response = {
            "status": "warning",
            "message": "Modified 8 elements; 2 failed.",
            "data": {"succeeded_count": 8, "failed_count": 2},
            "warnings": ["Some elements could not be modified."],
            "errors": [],
            "metadata": {"schema_version": "1.0", "source": "native_route"},
        }

        rendered = render_response(response)

        self.assertIn("### Warnings", rendered)
        self.assertIn("Some elements could not be modified.", rendered)

    def test_standard_error_envelope_renders_structured_errors(self):
        response = {
            "status": "error",
            "message": "No active Revit document is available.",
            "data": {},
            "warnings": [],
            "errors": [
                {
                    "code": "no_active_document",
                    "message": "No active Revit document is available.",
                    "details": {},
                    "recoverable": True,
                    "source": "revit_api",
                    "traceback": "stack",
                }
            ],
            "metadata": {"schema_version": "1.0", "source": "native_route"},
        }

        rendered = render_response(response)

        self.assertIn("## Error", rendered)
        self.assertIn("no_active_document: No active Revit document", rendered)
        self.assertNotIn("### Traceback", rendered)
        raw = extract_raw_json(rendered)
        self.assertEqual(raw["errors"][0]["traceback"], "stack")


if __name__ == "__main__":
    unittest.main()
