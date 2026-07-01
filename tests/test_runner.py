import asyncio
import contextlib
import io
import unittest
from unittest.mock import AsyncMock, patch

import main


class FakeStdin:
    def __init__(self, interactive=False):
        self.interactive = interactive

    def isatty(self):
        return self.interactive


class FakeHttpClient:
    def __init__(self, closed=False):
        self.is_closed = closed
        self.closed_count = 0

    async def aclose(self):
        self.closed_count += 1
        self.is_closed = True


class RunnerTests(unittest.TestCase):
    def setUp(self):
        main._http_client = None

    def tearDown(self):
        main._http_client = None

    def test_parse_transport_selects_existing_flags(self):
        cases = [
            ([], "stdio"),
            (["--sse"], "sse"),
            (["--streamable-http"], "streamable-http"),
            (["--http"], "streamable-http"),
            (["--combined"], "combined"),
        ]

        for argv, expected in cases:
            with self.subTest(argv=argv):
                self.assertEqual(main.parse_transport(argv), expected)

    def test_parse_profile_selects_existing_flags(self):
        cases = [
            ([], "full"),
            (["--profile", "read_only"], "read_only"),
            (["--profile", "gpt-safe"], "gpt-safe"),
            (["--profile", "full"], "full"),
            (["--streamable-http", "--profile", "gpt-safe"], "gpt-safe"),
        ]

        for argv, expected in cases:
            with self.subTest(argv=argv):
                self.assertEqual(main.parse_profile(argv), expected)

    def test_parse_profile_rejects_invalid_values(self):
        with self.assertRaisesRegex(ValueError, "Unknown tool profile"):
            main.parse_profile(["--profile", "unsafe"])
        with self.assertRaisesRegex(ValueError, "requires one of"):
            main.parse_profile(["--profile"])

    def test_main_dispatches_selected_transports(self):
        cases = [
            ([], "stdio"),
            (["--sse"], "sse"),
            (["--streamable-http"], "streamable-http"),
            (["--http"], "streamable-http"),
        ]

        for argv, expected in cases:
            with self.subTest(argv=argv):
                stdout = io.StringIO()
                stderr = io.StringIO()
                with patch.object(main.sys, "stdin", FakeStdin(False)):
                    with patch.object(main.anyio, "run") as run:
                        with contextlib.redirect_stdout(stdout):
                            with contextlib.redirect_stderr(stderr):
                                exit_code = main.main(argv)

                self.assertEqual(exit_code, 0)
                run.assert_called_once_with(main.run_transport_async, expected)
                self.assertEqual(stdout.getvalue(), "")
                self.assertEqual(stderr.getvalue(), "")

    def test_main_combined_logs_to_stderr_only(self):
        stdout = io.StringIO()
        stderr = io.StringIO()

        with patch.object(main.sys, "stdin", FakeStdin(False)):
            with patch.object(main.anyio, "run") as run:
                with contextlib.redirect_stdout(stdout):
                    with contextlib.redirect_stderr(stderr):
                        exit_code = main.main(["--combined"])

        self.assertEqual(exit_code, 0)
        run.assert_called_once_with(main.run_transport_async, "combined")
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("Starting combined server", stderr.getvalue())

    def test_main_keyboard_interrupt_exits_cleanly(self):
        stdout = io.StringIO()
        stderr = io.StringIO()

        with patch.object(main.sys, "stdin", FakeStdin(False)):
            with patch.object(main.anyio, "run", side_effect=KeyboardInterrupt):
                with contextlib.redirect_stdout(stdout):
                    with contextlib.redirect_stderr(stderr):
                        exit_code = main.main([])

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "Shutdown requested; exiting.\n")

    def test_stdio_hint_is_stderr_only_for_interactive_default(self):
        stdout = io.StringIO()
        stderr = io.StringIO()

        with patch.object(main.sys, "stdin", FakeStdin(True)):
            with patch.object(main.anyio, "run"):
                with contextlib.redirect_stdout(stdout):
                    with contextlib.redirect_stderr(stderr):
                        exit_code = main.main([])

        self.assertEqual(exit_code, 0)
        self.assertEqual(stdout.getvalue(), "")
        self.assertIn("Starting stdio MCP server", stderr.getvalue())

    def test_run_transport_async_dispatches_and_cleans_up(self):
        cases = [
            ("stdio", "run_stdio_async"),
            ("sse", "run_sse_async"),
            ("streamable-http", "run_streamable_http_async"),
        ]

        async def run_case(transport, method_name):
            transport_mock = AsyncMock()
            cleanup_mock = AsyncMock()
            with patch.object(main.mcp, method_name, transport_mock):
                with patch.object(main, "close_http_client", cleanup_mock):
                    await main.run_transport_async(transport)

            transport_mock.assert_awaited_once_with()
            cleanup_mock.assert_awaited_once_with()

        for transport, method_name in cases:
            with self.subTest(transport=transport):
                asyncio.run(run_case(transport, method_name))

    def test_run_transport_async_dispatches_combined(self):
        transport_mock = AsyncMock()
        cleanup_mock = AsyncMock()

        async def run_case():
            with patch.object(main, "run_combined_async", transport_mock):
                with patch.object(main, "close_http_client", cleanup_mock):
                    await main.run_transport_async("combined")

        asyncio.run(run_case())
        transport_mock.assert_awaited_once_with()
        cleanup_mock.assert_awaited_once_with()

    def test_run_transport_async_cleans_up_on_error(self):
        transport_error = RuntimeError("boom")
        transport_mock = AsyncMock(side_effect=transport_error)
        cleanup_mock = AsyncMock()

        async def run_case():
            with patch.object(main.mcp, "run_stdio_async", transport_mock):
                with patch.object(main, "close_http_client", cleanup_mock):
                    with self.assertRaises(RuntimeError):
                        await main.run_transport_async("stdio")

        asyncio.run(run_case())
        cleanup_mock.assert_awaited_once_with()

    def test_run_transport_async_rejects_unknown_transport(self):
        cleanup_mock = AsyncMock()

        async def run_case():
            with patch.object(main, "close_http_client", cleanup_mock):
                with self.assertRaisesRegex(ValueError, "Unknown transport"):
                    await main.run_transport_async("bad")

        asyncio.run(run_case())
        cleanup_mock.assert_awaited_once_with()

    def test_close_http_client_closes_open_client(self):
        client = FakeHttpClient()
        main._http_client = client

        asyncio.run(main.close_http_client())

        self.assertTrue(client.is_closed)
        self.assertEqual(client.closed_count, 1)
        self.assertIsNone(main._http_client)

    def test_close_http_client_ignores_missing_or_closed_client(self):
        asyncio.run(main.close_http_client())
        self.assertIsNone(main._http_client)

        client = FakeHttpClient(closed=True)
        main._http_client = client
        asyncio.run(main.close_http_client())

        self.assertEqual(client.closed_count, 0)
        self.assertIsNone(main._http_client)


if __name__ == "__main__":
    unittest.main()
