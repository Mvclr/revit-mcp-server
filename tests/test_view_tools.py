import asyncio
import unittest

from mcp.server.fastmcp import Image

from tools.view_tools import register_view_tools


class FakeMcp:
    def __init__(self):
        self.tools = {}

    def tool(self):
        def decorator(func):
            self.tools[func.__name__] = func
            return func

        return decorator


class ViewToolTests(unittest.TestCase):
    def test_get_revit_view_returns_image_unchanged(self):
        image = Image(data=b"abc", format="png")
        fake_mcp = FakeMcp()

        async def revit_image(endpoint, ctx=None):
            return image

        register_view_tools(fake_mcp, None, None, revit_image)
        result = asyncio.run(fake_mcp.tools["get_revit_view"]("Level 1"))

        self.assertIs(result, image)

    def test_get_revit_view_returns_string_errors_unchanged(self):
        fake_mcp = FakeMcp()

        async def revit_image(endpoint, ctx=None):
            return "Error: 404 - view not found"

        register_view_tools(fake_mcp, None, None, revit_image)
        result = asyncio.run(fake_mcp.tools["get_revit_view"]("Missing"))

        self.assertEqual(result, "Error: 404 - view not found")


if __name__ == "__main__":
    unittest.main()
