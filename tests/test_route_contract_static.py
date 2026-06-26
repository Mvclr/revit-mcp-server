import unittest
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


if __name__ == "__main__":
    unittest.main()
