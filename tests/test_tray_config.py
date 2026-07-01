import importlib.util
import json
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch


def load_tray_module():
    tray_path = Path(__file__).resolve().parents[1] / "packaging" / "tray.py"
    spec = importlib.util.spec_from_file_location("revit_mcp_packaging_tray", tray_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TrayConfigTests(unittest.TestCase):
    def test_write_claude_config_creates_revit_server(self):
        tray = load_tray_module()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            server_exe = tmp_path / "RevitMCP" / "revit-mcp-server.exe"
            server_exe.parent.mkdir()
            server_exe.write_text("", encoding="utf-8")

            with patch.dict("os.environ", {"APPDATA": str(tmp_path)}):
                with patch.object(tray, "is_claude_msix_installed", return_value=False):
                    tray.write_claude_config(server_exe)

            config_path = tmp_path / "Claude" / "claude_desktop_config.json"
            config = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(
                config["mcpServers"]["revit"],
                {"command": str(server_exe.resolve()), "args": []},
            )
            self.assertTrue(Path(config["mcpServers"]["revit"]["command"]).is_absolute())

    def test_write_claude_config_preserves_existing_servers(self):
        tray = load_tray_module()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "Claude" / "claude_desktop_config.json"
            config_path.parent.mkdir()
            config_path.write_text(
                json.dumps({"mcpServers": {"other": {"command": "other.exe", "args": []}}}),
                encoding="utf-8",
            )
            server_exe = tmp_path / "revit-mcp-server.exe"
            server_exe.write_text("", encoding="utf-8")

            with patch.dict("os.environ", {"APPDATA": str(tmp_path)}):
                with patch.object(tray, "is_claude_msix_installed", return_value=False):
                    tray.write_claude_config(server_exe)

            config = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertEqual(config["mcpServers"]["other"], {"command": "other.exe", "args": []})
            self.assertEqual(config["mcpServers"]["revit"]["command"], str(server_exe.resolve()))

    def test_write_claude_config_backs_up_malformed_file(self):
        tray = load_tray_module()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            config_path = tmp_path / "Claude" / "claude_desktop_config.json"
            config_path.parent.mkdir()
            config_path.write_text("{not json", encoding="utf-8")
            server_exe = tmp_path / "revit-mcp-server.exe"
            server_exe.write_text("", encoding="utf-8")

            with patch.dict("os.environ", {"APPDATA": str(tmp_path)}):
                with patch.object(tray, "is_claude_msix_installed", return_value=False):
                    tray.write_claude_config(server_exe)

            self.assertTrue(config_path.with_suffix(".json.bak").exists())
            config = json.loads(config_path.read_text(encoding="utf-8"))
            self.assertIn("revit", config["mcpServers"])

    def test_server_args_default_to_gpt_safe_http(self):
        tray = load_tray_module()

        self.assertEqual(tray.server_args(), ["--streamable-http", "--profile", "gpt-safe"])
        self.assertEqual(tray.GPT_MCP_URL, "http://localhost:8000/mcp")

    def test_ai_client_mode_defaults_to_gpt_without_registry(self):
        tray = load_tray_module()

        with patch.object(tray, "winreg", None):
            self.assertEqual(tray.read_ai_client_mode(), "gpt")

    def test_ai_client_mode_falls_back_to_gpt_for_invalid_registry_value(self):
        tray = load_tray_module()

        class FakeKey:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        fake_winreg = SimpleNamespace(
            HKEY_CURRENT_USER=object(),
            OpenKey=lambda root, path: FakeKey(),
            QueryValueEx=lambda key, name: ("bad-value", None),
        )

        with patch.object(tray, "winreg", fake_winreg):
            self.assertEqual(tray.read_ai_client_mode(), "gpt")

    def test_gpt_mode_starts_server_and_does_not_write_claude_config(self):
        tray = load_tray_module()
        server_exe = Path("C:/RevitMCP/revit-mcp-server.exe")
        fake_proc = object()

        with patch.object(tray, "start_server", return_value=fake_proc) as start_server:
            with patch.object(tray, "write_claude_config") as write_claude_config:
                with patch.object(tray, "log_path", return_value=Path("C:/RevitMCP/tray.log")):
                    result = tray.configure_ai_client(server_exe, "gpt")

        self.assertIs(result, fake_proc)
        start_server.assert_called_once()
        write_claude_config.assert_not_called()

    def test_claude_mode_writes_config_and_does_not_start_server(self):
        tray = load_tray_module()
        server_exe = Path("C:/RevitMCP/revit-mcp-server.exe")

        with patch.object(tray, "start_server") as start_server:
            with patch.object(tray, "write_claude_config") as write_claude_config:
                with patch.object(tray, "append_log"):
                    result = tray.configure_ai_client(server_exe, "claude")

        self.assertIsNone(result)
        write_claude_config.assert_called_once_with(server_exe)
        start_server.assert_not_called()

    def test_start_server_uses_gpt_safe_http_args(self):
        tray = load_tray_module()
        captured = {}

        class FakePopen:
            def __init__(self, command, **kwargs):
                captured["command"] = command
                captured["kwargs"] = kwargs
                kwargs["stdout"].close()

        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            server_exe = tmp_path / "revit-mcp-server.exe"
            server_exe.write_text("", encoding="utf-8")

            with patch.object(tray.subprocess, "Popen", FakePopen):
                tray.start_server(server_exe, tmp_path / "tray.log")

            self.assertEqual(
                captured["command"],
                [str(server_exe), "--streamable-http", "--profile", "gpt-safe"],
            )
            self.assertEqual(captured["kwargs"]["stdin"], subprocess.PIPE)


if __name__ == "__main__":
    unittest.main()
