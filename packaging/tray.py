"""Windows tray app for managing the bundled Revit MCP server."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import winreg
except ImportError:  # pragma: no cover - Windows-only in packaged builds.
    winreg = None


ROUTES_HEALTH_URL = "http://127.0.0.1:48884/revit_mcp/status/"
GPT_MCP_URL = "http://localhost:8000/mcp"
DEFAULT_SERVER_ARGS = ["--streamable-http", "--profile", "gpt-safe"]
AI_CLIENT_REG_PATH = r"Software\RevitMCP"
AI_CLIENT_REG_VALUE = "AIClient"
POLL_SECONDS = 3
MAX_RESTARTS = 3
RESTART_WINDOW_SECONDS = 60

_proc: subprocess.Popen | None = None
_icon = None
_healthy = False
_ai_client_mode = "gpt"
_restart_times: deque[float] = deque()
_state_lock = threading.Lock()


def appdata_dir() -> Path:
    return Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))


def log_path() -> Path:
    path = appdata_dir() / "RevitMCP" / "tray.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def append_log(message: str) -> None:
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with log_path().open("a", encoding="utf-8") as log_file:
        log_file.write(f"{timestamp} {message}\n")


def claude_config_path() -> Path:
    return appdata_dir() / "Claude" / "claude_desktop_config.json"


def _read_json_config(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as config_file:
            parsed = json.load(config_file)
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, OSError):
        backup = path.with_suffix(path.suffix + ".bak")
        try:
            os.replace(path, backup)
            append_log(f"Malformed Claude config moved to {backup}")
        except OSError as exc:
            append_log(f"Claude config backup failed: {exc}")
        return {}


def write_claude_config(server_exe: Path) -> None:
    """Create or merge Claude Desktop MCP config for the bundled server."""
    server_exe = server_exe.resolve()
    if not server_exe.is_absolute():
        raise ValueError("server_exe must resolve to an absolute path")

    path = claude_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    config = _read_json_config(path)
    servers = config.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
        config["mcpServers"] = servers

    servers["revit"] = {"command": str(server_exe), "args": []}

    tmp_path = path.with_suffix(path.suffix + ".tmp")
    try:
        with tmp_path.open("w", encoding="utf-8") as config_file:
            json.dump(config, config_file, indent=2)
            config_file.write("\n")
        os.replace(tmp_path, path)
        with path.open("r", encoding="utf-8") as config_file:
            json.load(config_file)
    except OSError as exc:
        append_log(
            "Claude config write failed - apply MSIX symlink fix (see installer). "
            f"Details: {exc}"
        )
        raise

    if is_claude_msix_installed():
        append_log(
            "Claude Desktop appears to be MSIX-installed. Re-run the installer "
            "to apply the config-path symlink fix if Claude does not show revit."
        )


def is_claude_msix_installed() -> bool:
    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-ExecutionPolicy",
                "Bypass",
                "-Command",
                "Get-AppxPackage -Name Claude",
            ],
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        append_log(f"MSIX detection skipped: {exc}")
        return False
    return result.returncode == 0 and bool(result.stdout.strip())


def routes_alive() -> bool:
    try:
        with urllib.request.urlopen(ROUTES_HEALTH_URL, timeout=2) as response:
            return 200 <= response.status < 300
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


def normalize_ai_client_mode(value: str | None) -> str:
    if value is None:
        return "gpt"
    normalized = str(value).strip().lower()
    if normalized in ("gpt", "claude"):
        return normalized
    return "gpt"


def read_ai_client_mode() -> str:
    if winreg is None:
        return "gpt"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, AI_CLIENT_REG_PATH) as key:
            value, _ = winreg.QueryValueEx(key, AI_CLIENT_REG_VALUE)
        return normalize_ai_client_mode(value)
    except OSError:
        return "gpt"


def server_args() -> list[str]:
    return list(DEFAULT_SERVER_ARGS)


def configure_ai_client(server_exe: Path, ai_client_mode: str | None = None) -> subprocess.Popen | None:
    mode = normalize_ai_client_mode(ai_client_mode or read_ai_client_mode())
    if mode == "claude":
        write_claude_config(server_exe)
        append_log("Claude Desktop mode configured; tray will not start HTTP MCP server")
        return None
    return start_server(server_exe, log_path())


def start_server(exe: Path, server_log_path: Path) -> subprocess.Popen:
    server_log_path.parent.mkdir(parents=True, exist_ok=True)
    log_file = server_log_path.open("a", encoding="utf-8")
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    command = [str(exe)] + server_args()
    return subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=log_file,
        stderr=subprocess.STDOUT,
        cwd=str(exe.parent),
        creationflags=creationflags,
    )


def stop_server(proc: subprocess.Popen | None) -> None:
    if proc is None or proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=2)


def make_icon(healthy: bool):
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    fill = (27, 153, 74, 255) if healthy else (210, 48, 48, 255)
    outline = (16, 72, 45, 255) if healthy else (110, 25, 25, 255)
    draw.ellipse((8, 8, 56, 56), fill=fill, outline=outline, width=4)
    draw.rectangle((20, 29, 44, 35), fill=(255, 255, 255, 235))
    return image


def _server_exe_path() -> Path:
    base_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    candidates = [
        Path(sys.executable).with_name("revit-mcp-server.exe"),
        base_dir / "revit-mcp-server.exe",
        Path(__file__).resolve().parent / "dist" / "revit-mcp-server.exe",
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate.resolve()
    return candidates[0].resolve()


def _can_restart() -> bool:
    now = time.monotonic()
    while _restart_times and now - _restart_times[0] > RESTART_WINDOW_SECONDS:
        _restart_times.popleft()
    if len(_restart_times) >= MAX_RESTARTS:
        return False
    _restart_times.append(now)
    return True


def _status_text() -> str:
    if _ai_client_mode == "claude":
        return "Status: Claude Desktop mode configured"
    if _proc is None or _proc.poll() is not None:
        return "Status: server stopped"
    prefix = "Status: GPT MCP running"
    return "{}; Routes connected".format(prefix) if _healthy else "{}; waiting for Revit".format(prefix)


def _restart_server(icon=None, item=None) -> None:
    del icon, item
    global _proc
    if _ai_client_mode == "claude":
        append_log("Restart ignored in Claude Desktop mode")
        return
    with _state_lock:
        stop_server(_proc)
        _proc = start_server(_server_exe_path(), log_path())
    append_log("Server restarted from tray menu")


def _show_logs(icon=None, item=None) -> None:
    del icon, item
    path = log_path()
    path.touch(exist_ok=True)
    subprocess.Popen(["notepad.exe", str(path)])


def _copy_gpt_url(icon=None, item=None) -> None:
    del icon, item
    try:
        subprocess.run(
            ["powershell.exe", "-NoProfile", "-Command", "Set-Clipboard -Value '{}'".format(GPT_MCP_URL)],
            check=False,
            timeout=5,
        )
        append_log("GPT MCP URL copied to clipboard: {}".format(GPT_MCP_URL))
    except (OSError, subprocess.TimeoutExpired) as exc:
        append_log("Could not copy GPT MCP URL: {}".format(exc))


def _open_chatgpt(icon=None, item=None) -> None:
    del icon, item
    webbrowser.open("https://chatgpt.com/")


def _quit(icon=None, item=None) -> None:
    del item
    global _proc
    append_log("Tray exiting")
    with _state_lock:
        stop_server(_proc)
        _proc = None
    if icon is not None:
        icon.stop()


def _poll_loop() -> None:
    global _healthy, _proc
    while True:
        time.sleep(POLL_SECONDS)
        with _state_lock:
            if _ai_client_mode == "claude":
                continue
            if _proc is not None and _proc.poll() is not None:
                append_log(f"Server exited with code {_proc.returncode}")
                _proc = None
                if _can_restart():
                    try:
                        _proc = start_server(_server_exe_path(), log_path())
                        append_log("Server auto-restarted after crash")
                    except OSError as exc:
                        append_log(f"Server auto-restart failed: {exc}")
                else:
                    append_log("Server auto-restart suppressed to avoid crash loop")
            new_health = routes_alive()
            if new_health != _healthy:
                _healthy = new_health
                if _icon is not None:
                    _icon.icon = make_icon(_healthy)
                    _icon.update_menu()


def main() -> None:
    global _proc, _icon, _healthy, _ai_client_mode
    import pystray

    server_exe = _server_exe_path()
    _ai_client_mode = read_ai_client_mode()
    append_log(f"Using server executable: {server_exe}")
    append_log("AI client mode: {}".format(_ai_client_mode))
    append_log("Default GPT MCP URL: {}".format(GPT_MCP_URL))
    append_log("Server args: {}".format(" ".join(server_args())))

    if server_exe.exists():
        _proc = configure_ai_client(server_exe, _ai_client_mode)
        if _proc is not None:
            append_log("Server started")
    else:
        append_log(f"Server executable not found: {server_exe}")

    _healthy = False if _ai_client_mode == "claude" else routes_alive()
    menu_items = [
        pystray.MenuItem(lambda item: _status_text(), None, enabled=False),
    ]
    if _ai_client_mode == "gpt":
        menu_items.extend([
            pystray.MenuItem("Copy GPT MCP URL", _copy_gpt_url),
            pystray.MenuItem("Open ChatGPT", _open_chatgpt),
            pystray.MenuItem("Restart server", _restart_server),
        ])
    menu_items.extend([
        pystray.MenuItem("Show logs", _show_logs),
        pystray.MenuItem("Quit", _quit),
    ])
    menu = pystray.Menu(*menu_items)
    _icon = pystray.Icon("RevitMCP", make_icon(_healthy), "Revit MCP", menu)
    threading.Thread(target=_poll_loop, daemon=True).start()
    _icon.run()


if __name__ == "__main__":
    main()
