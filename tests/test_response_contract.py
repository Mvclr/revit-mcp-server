import unittest

from tools.response_contract import is_standard_response, normalize_response


class ResponseContractTests(unittest.TestCase):
    def assert_envelope(self, response):
        self.assertTrue(is_standard_response(response))
        self.assertIn(response["status"], {"success", "warning", "error"})
        self.assertIsInstance(response["message"], str)
        self.assertIsInstance(response["data"], dict)
        self.assertIsInstance(response["warnings"], list)
        self.assertIsInstance(response["errors"], list)
        self.assertIsInstance(response["metadata"], dict)
        self.assertEqual(response["metadata"]["schema_version"], "1.0")

    def test_standard_response_passes_through_with_endpoint_and_http_status(self):
        response = {
            "status": "success",
            "message": "Done.",
            "data": {"item": {"name": "Level 1"}},
            "warnings": [],
            "errors": [],
            "metadata": {"schema_version": "1.0", "source": "native_route"},
        }

        normalized = normalize_response(response, endpoint="/list_levels/", http_status=200)

        self.assert_envelope(normalized)
        self.assertEqual(normalized["metadata"]["source"], "native_route")
        self.assertEqual(normalized["metadata"]["endpoint"], "list_levels")
        self.assertEqual(normalized["metadata"]["http_status"], 200)

    def test_legacy_success_preserves_all_fields_under_data(self):
        legacy = {
            "status": "success",
            "message": "Created wall.",
            "element_id": 123,
            "nested": {"type_id": 456},
        }

        normalized = normalize_response(legacy, endpoint="/create_wall/", http_status=200)

        self.assert_envelope(normalized)
        self.assertEqual(normalized["status"], "success")
        self.assertEqual(normalized["message"], "Created wall.")
        self.assertEqual(normalized["data"]["element_id"], 123)
        self.assertEqual(normalized["data"]["nested"]["type_id"], 456)
        self.assertEqual(normalized["metadata"]["source"], "legacy_adapter")
        self.assertTrue(normalized["metadata"]["legacy_shape"])

    def test_legacy_error_becomes_structured_error(self):
        normalized = normalize_response(
            {"error": "No active Revit document", "traceback": "stack"},
            endpoint="/model_info/",
            http_status=503,
        )

        self.assert_envelope(normalized)
        self.assertEqual(normalized["status"], "error")
        self.assertEqual(normalized["errors"][0]["code"], "route_error")
        self.assertTrue(normalized["errors"][0]["recoverable"])
        self.assertIn("traceback", normalized["errors"][0])

    def test_http_string_error_becomes_structured_error(self):
        normalized = normalize_response(
            "Error: 500 - Internal Server Error",
            endpoint="/list_levels/",
        )

        self.assert_envelope(normalized)
        self.assertEqual(normalized["status"], "error")
        self.assertEqual(normalized["metadata"]["http_status"], 500)
        self.assertEqual(normalized["errors"][0]["code"], "http_error")


if __name__ == "__main__":
    unittest.main()
