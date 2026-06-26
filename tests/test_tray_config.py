import importlib.util
import json
from pathlib import Path


def load_tray_module():
    tray_path = Path(__file__).resolve().parents[1] / "packaging" / "tray.py"
    spec = importlib.util.spec_from_file_location("revit_mcp_packaging_tray", tray_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_write_claude_config_creates_revit_server(monkeypatch, tmp_path):
    tray = load_tray_module()
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(tray, "is_claude_msix_installed", lambda: False)

    server_exe = tmp_path / "RevitMCP" / "revit-mcp-server.exe"
    server_exe.parent.mkdir()
    server_exe.write_text("", encoding="utf-8")

    tray.write_claude_config(server_exe)

    config_path = tmp_path / "Claude" / "claude_desktop_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["mcpServers"]["revit"] == {
        "command": str(server_exe.resolve()),
        "args": [],
    }
    assert Path(config["mcpServers"]["revit"]["command"]).is_absolute()


def test_write_claude_config_preserves_existing_servers(monkeypatch, tmp_path):
    tray = load_tray_module()
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(tray, "is_claude_msix_installed", lambda: False)

    config_path = tmp_path / "Claude" / "claude_desktop_config.json"
    config_path.parent.mkdir()
    config_path.write_text(
        json.dumps({"mcpServers": {"other": {"command": "other.exe", "args": []}}}),
        encoding="utf-8",
    )
    server_exe = tmp_path / "revit-mcp-server.exe"
    server_exe.write_text("", encoding="utf-8")

    tray.write_claude_config(server_exe)

    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert config["mcpServers"]["other"] == {"command": "other.exe", "args": []}
    assert config["mcpServers"]["revit"]["command"] == str(server_exe.resolve())


def test_write_claude_config_backs_up_malformed_file(monkeypatch, tmp_path):
    tray = load_tray_module()
    monkeypatch.setenv("APPDATA", str(tmp_path))
    monkeypatch.setattr(tray, "is_claude_msix_installed", lambda: False)

    config_path = tmp_path / "Claude" / "claude_desktop_config.json"
    config_path.parent.mkdir()
    config_path.write_text("{not json", encoding="utf-8")
    server_exe = tmp_path / "revit-mcp-server.exe"
    server_exe.write_text("", encoding="utf-8")

    tray.write_claude_config(server_exe)

    assert config_path.with_suffix(".json.bak").exists()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    assert "revit" in config["mcpServers"]
