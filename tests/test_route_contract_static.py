import unittest
import ast
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class RouteContractStaticTests(unittest.TestCase):
    def test_routes_make_response_is_centralized_in_utils(self):
        offenders = []
        for path in (ROOT / "revit_mcp").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            if path.name == "utils.py":
                continue
            if "routes.make_response" in text:
                offenders.append(str(path.relative_to(ROOT)))

        self.assertEqual(offenders, [])

    def test_route_modules_do_not_use_compatibility_make_response(self):
        offenders = []
        for path in (ROOT / "revit_mcp").glob("*.py"):
            if path.name == "utils.py":
                continue
            text = path.read_text(encoding="utf-8")
            if "make_response" in text:
                offenders.append(str(path.relative_to(ROOT)))

        self.assertEqual(offenders, [])

    def test_tool_http_endpoints_have_matching_routes(self):
        routes = set()
        route_pattern = re.compile(
            r"@api\.route\([\"']([^\"']+)[\"'], methods=\[[\"']([A-Z]+)[\"']\]\)"
        )
        for path in (ROOT / "revit_mcp").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for endpoint, method in route_pattern.findall(text):
                routes.add((method, endpoint))

        missing = []
        for path in (ROOT / "tools").glob("*_tools.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for function in ast.walk(tree):
                if not isinstance(function, ast.AsyncFunctionDef):
                    continue
                for call in ast.walk(function):
                    if not isinstance(call, ast.Call):
                        continue
                    if not isinstance(call.func, ast.Name):
                        continue
                    if call.func.id not in ("revit_get", "revit_post"):
                        continue
                    if not call.args or not isinstance(call.args[0], ast.Constant):
                        continue
                    method = "GET" if call.func.id == "revit_get" else "POST"
                    endpoint = call.args[0].value
                    if (method, endpoint) not in routes:
                        missing.append(
                            "{}:{} -> {} {}".format(
                                path.relative_to(ROOT), function.name, method, endpoint
                            )
                        )

        self.assertEqual(missing, [])

    def test_canonical_tool_name_routes_exist_for_public_aliases(self):
        routes = set()
        route_pattern = re.compile(
            r"@api\.route\([\"']([^\"']+)[\"'], methods=\[[\"']([A-Z]+)[\"']\]\)"
        )
        for path in (ROOT / "revit_mcp").glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for endpoint, method in route_pattern.findall(text):
                routes.add((method, endpoint))

        expected = {
            ("POST", "/create_line_based_element/"),
            ("POST", "/create_surface_based_element/"),
            ("POST", "/create_structural_framing/"),
            ("POST", "/check_clashes/"),
            ("POST", "/ai_element_filter/"),
            ("GET", "/analyze_model_statistics/"),
            ("GET", "/get_element_properties/<element_id>"),
        }

        self.assertEqual(sorted(expected - routes), [])


if __name__ == "__main__":
    unittest.main()
