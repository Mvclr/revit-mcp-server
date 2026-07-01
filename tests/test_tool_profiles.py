import unittest

from tools import ALL_TOOLS, GPT_SAFE_TOOLS, READ_ONLY_TOOLS, allowed_tools_for_profile, register_tools


class FakeMcp:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def decorator(func):
            self.tools[func.__name__] = func
            return func

        return decorator


class ToolProfileTests(unittest.TestCase):
    def register_profile(self, profile):
        fake = FakeMcp()
        proxy = register_tools(fake, None, None, None, profile=profile)
        return fake.tools, proxy

    def test_allowed_tools_for_profile(self):
        self.assertEqual(allowed_tools_for_profile("read_only"), READ_ONLY_TOOLS)
        self.assertEqual(allowed_tools_for_profile("gpt-safe"), GPT_SAFE_TOOLS)
        self.assertEqual(allowed_tools_for_profile("full"), ALL_TOOLS)
        with self.assertRaisesRegex(ValueError, "Unknown tool profile"):
            allowed_tools_for_profile("bad")

    def test_read_only_profile_excludes_mutating_tools(self):
        tools, proxy = self.register_profile("read_only")

        self.assertEqual(set(tools), READ_ONLY_TOOLS)
        self.assertNotIn("delete_elements", tools)
        self.assertNotIn("create_level", tools)
        self.assertNotIn("execute_revit_code", tools)
        self.assertIn("delete_elements", proxy.skipped_tools)

    def test_gpt_safe_profile_excludes_destructive_tools(self):
        tools, _ = self.register_profile("gpt-safe")

        self.assertEqual(set(tools), GPT_SAFE_TOOLS)
        self.assertIn("export_document", tools)
        self.assertIn("export_ifc", tools)
        self.assertNotIn("delete_elements", tools)
        self.assertNotIn("modify_element", tools)
        self.assertNotIn("set_parameter", tools)
        self.assertNotIn("transform_elements", tools)
        self.assertNotIn("execute_revit_code", tools)

    def test_full_profile_registers_all_tools(self):
        tools, _ = self.register_profile("full")

        self.assertEqual(set(tools), ALL_TOOLS)
        self.assertEqual(len(tools), 48)


if __name__ == "__main__":
    unittest.main()
