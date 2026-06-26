Below is the complete, self-contained spec file (fenced so you can save it as `SPECS.md` and hand it to Codex), followed by a separate, ordered list of tasks that only you can perform — they require physical machine access, credentials, or Revit-GUI verification that no agent can do autonomously.

## Spec file (save as `SPECS.md` in the repo root)

````markdown
# Revit MCP Server — Packaging & Hardening Implementation Spec

## 0. Project context

Target repo: `Demolinator/revit-mcp-server` — an MCP server (CPython 3.11+ / FastMCP) that bridges AI clients (Claude Desktop) to Autodesk Revit (2024–2027) through pyRevit's Routes HTTP API (`http://127.0.0.1:48884`). The dual-runtime architecture is:

- `main.py` + `tools/` — CPython MCP server process (the side Claude Desktop spawns).
- `startup.py` + `revit_mcp/` — IronPython 2.7 route handlers loaded inside Revit by pyRevit.

pyRevit Routes ships with **no authentication** and binds to `0.0.0.0` by default; that is the security floor this spec addresses.【turn2fetch0】【turn1search14】 The 48 existing tools accept millimetres and convert to Revit's internal feet; multi-version `ElementId` differences (2024+ uses `System.Int64` / `.Value`, older uses `int` / `.IntegerValue`) are centralised in `get_element_id_value()` and `make_element_id()`.

## 1. Goal

Deliver a one-click Windows installer (`RevitMCP-Setup.exe`) that, on a clean architect workstation, installs pyRevit, the MCP server extension, a PyStray tray app, and the Claude Desktop config — so a non-dev user opens Revit, sees a green tray icon, opens Claude Desktop, and the 48 `revit` tools are already connected. No terminal, no JSON editing. A deferred hardening phase adds token auth, audit logging, and dry-run mode.

## 2. Scope

**In scope (Phase 1–3, ship-blocking):**
- PyInstaller bundling of `main.py` into a single `revit-mcp-server.exe`.
- PyStray tray app (`RevitMCP.exe`) that manages the server subprocess, polls Routes health, writes Claude config, exposes Start/Stop/Restart/Show logs.
- Inno Setup installer that installs pyRevit silently, drops the extension, writes the security-floor config (`127.0.0.1`), writes Claude config, registers autostart.
- MSIX config-path symlink handling for Claude Desktop.

**Deferred (Phase 4–5, gated behind a successful pilot — spec included so Codex can execute after the gate is cleared):**
- Token authentication middleware on Routes.
- Audit log + undo-snapshot for modify tools.
- Dry-run / preview mode.
- Concurrency lock around Revit API calls.
- Custom architect-facing tools (`create_sheets_batch`, `purge_families_deep`, worksharing-aware modify wrappers).

**Out of scope:** the 48 existing tools' logic, the Revit-side route handlers (except where Phase 4/5 add new ones), Claude Desktop itself, Revit licensing, office network config.

## 3. Repo layout (existing, do not restructure)

```
revit-mcp-server/
├── main.py                 # CPython entrypoint, FastMCP server
├── tools/                  # MCP tool definitions (CPython)
│   └── __init__.py
├── revit_mcp/              # IronPython route handlers loaded by pyRevit
├── startup.py              # pyRevit extension entry; registers routes
├── extension.json          # pyRevit extension metadata
├── pyproject.toml          # uv/pip deps
├── uv.lock
├── requirements.txt
└── LLM.txt                 # context for AI assistants
```

New directories this spec creates:

```
├── packaging/              # all build/packaging assets
│   ├── tray.py             # PyStray wrapper
│   ├── tray.spec           # PyInstaller spec for tray
│   ├── server.spec         # PyInstaller spec for server
│   ├── build.ps1           # one-command build of both exes
│   └── installer.iss       # Inno Setup script
├── hardening/              # Phase 4/5 code (gated)
│   ├── _auth.py            # token middleware (IronPython)
│   ├── audit.py            # audit log writer (CPython)
│   └── dryrun.py           # preview-mode wrapper
└── tests/                  # extend existing tests/
```

## 4. Deliverables

| ID | Deliverable | Path |
|----|-------------|------|
| D1 | Bundled server exe | `packaging/dist/revit-mcp-server.exe` |
| D2 | Bundled tray exe | `packaging/dist/RevitMCP.exe` |
| D3 | Build script | `packaging/build.ps1` |
| D4 | Installer | `packaging/dist/RevitMCP-Setup.exe` |
| D5 | Seed pyRevit config template | `packaging/seed/pyRevit_config.ini` |
| D6 | Claude config injector | bundled into D2 |
| D7 | Auth middleware (deferred) | `hardening/_auth.py` + `revit_mcp/_auth.py` |
| D8 | Audit log (deferred) | `hardening/audit.py` |
| D9 | Dry-run wrapper (deferred) | `hardening/dryrun.py` |
| D10 | Custom tools (deferred) | `revit_mcp/sheets.py`, `revit_mcp/purge.py`, `revit_mcp/workshare.py` + `tools/` definitions |

## 5. Constraints & conventions

- **Two Python runtimes.** CPython 3.11+ for `main.py`, `tools/`, `packaging/`, `hardening/audit.py`, `hardening/dryrun.py`. IronPython 2.7 for everything under `revit_mcp/` and `hardening/_auth.py` (runs inside Revit). IronPython 2.7 means: no f-strings, no `print()` as function-only (it works but keep `from __future__ import print_function` where needed), `urllib2` not `urllib.request`, `clr.AddReference()` for .NET, `System.*` types from `System` namespace.
- **Windows-only.** All paths use `pathlib.Path` or `os.path.join`; never hardcode `/`.
- **Units.** All new tools accept millimetres and convert to feet (`× 304.8`) before hitting the Revit API. Reuse existing conversion helpers; do not re-implement.
- **Multi-version Revit.** Use `get_element_id_value()` / `make_element_id()` from `revit_mcp/` helpers for all `ElementId` construction and value extraction. Never call `.IntegerValue` or `.Value` directly.【turn0search8】
- **pyRevit Routes signatures.** Route handlers are decorated with `@api.route('/path/')` and may take a `doc` argument the framework injects. The `Request` object exposes `.headers`, `.data`, `.query_params`, `.method`, `.path`.【turn2fetch0】【turn1search14】
- **FastMCP tool signatures.** Tools are `@mcp.tool()` decorated functions with type-hinted args and a docstring; the schema is auto-generated. Do not hand-write JSON schemas.【turn1search15】【turn1search16】
- **Claude Desktop config schema.** `{"mcpServers": {"revit": {"command": "<abs path>", "args": [...], "env": {...}}}}`. `command` must be an absolute path or on PATH; `args` is a list; `env` values must be strings.【turn2fetch1】
- **No new dependencies without listing them in `pyproject.toml`** and `requirements.txt` (keep both in sync — `requirements.txt` is for non-uv environments).
- **Never commit built artifacts** (`dist/`, `build/`, `*.exe`). Add to `.gitignore`.
- **Testing.** Every CPython module gets a `tests/test_<module>.py`. IronPython modules are tested manually via the Phase-gate protocol in §10 (no IronPython test runner is assumed).

## 6. Phase map & gating

```mermaid
flowchart LR
  P0["Phase 0<br/>Security floor<br/>seed config"] --> P1["Phase 1<br/>PyInstaller<br/>server.exe"]
  P1 --> P2["Phase 2<br/>Tray app<br/>RevitMCP.exe"]
  P2 --> P3["Phase 3<br/>Installer<br/>Setup.exe"]
  P3 --> GATE{"PILOT GATE<br/>2-3 architects<br/>3 days clean use"}
  GATE -->|clear| P4["Phase 4<br/>Harden<br/>auth+audit+dryrun"]
  P4 --> P5["Phase 5<br/>Custom tools<br/>sheets/purge/workshare"]
  GATE -->|block| FIX["Fix pilot issues<br/>then re-clear"]
```

Phases 0–3 are ship-blocking for the "tomorrow" deliverable. Phase 4–5 must **not** start until the pilot gate is cleared (see §10). Codex should stop after Phase 3 and report `READY FOR PILOT`.

---

## Phase 0 — Security floor (security, no auth)

### T0.1 — Create seed pyRevit config template

**Files:** `packaging/seed/pyRevit_config.ini` (new)

**Spec:** An INI file that, when copied to `%APPDATA%\pyRevit\pyRevit_config.ini`, forces the Routes server to bind to loopback only. This is the single mandatory security measure for the launch; full token auth is deferred to Phase 4.【turn0search10】

**Content (exact):**
```ini
[routes]
server_host = "127.0.0.1"
server_port = 48884
check_updates = False
```

**Acceptance:**
- File exists at the path above.
- A parser test (`tests/test_seed_config.py`) asserts `server_host == "127.0.0.1"` and `server_port == 48884`.
- Document in a comment header that this overrides pyRevit's `0.0.0.0` default.【turn0search4】

**Dependencies:** none.

---

## Phase 1 — PyInstaller bundling

### T1.1 — Create server PyInstaller spec

**Files:** `packaging/server.spec` (new), `packaging/build.ps1` (new, partial)

**Spec:** A PyInstaller spec that bundles `main.py` into a single-file `revit-mcp-server.exe` with all FastMCP / MCP SDK / pydantic / starlette / uvicorn / httpx / anyio dependencies collected. The exe must behave identically to `uv run main.py` on stdio (it is spawned by Claude Desktop via the stdio transport).【turn2search5】

**Build command (in `build.ps1`):**
```powershell
pyinstaller --onefile --name revit-mcp-server `
  --hidden-import mcp.server.fastmcp `
  --hidden-import mcp.server.stdio `
  --hidden-import uvicorn `
  --hidden-import starlette `
  --hidden-import anyio `
  --hidden-import httpx `
  --hidden-import pydantic `
  --collect-all mcp `
  --collect-all fastmcp `
  --collect-submodules starlette `
  --collect-data certifi `
  --distpath dist --workpath build `
  ../main.py
```
`--collect-all` and `--collect-submodules` are required because FastMCP and the MCP SDK use lazy/dynamic imports that PyInstaller's static analysis misses; without them you get runtime `ModuleNotFoundError`.【turn0search0】【turn1search0】

**Acceptance:**
- `packaging/dist/revit-mcp-server.exe` is produced (~30–60 MB).
- Running `dist\revit-mcp-server.exe` with no args hangs on stdin (correct stdio-server behaviour — do not add a `--help` that exits).
- MCP Inspector can connect: `mcp dev packaging/dist/revit-mcp-server.exe` → `http://127.0.0.1:6274` → `get_revit_status` returns a result (requires Revit + Routes running; see §10 manual T-M3).
- If a hidden import is missing at runtime, add it to the spec and rebuild — do not patch at runtime.

**Testing:** `tests/test_build_server.py` — invokes `packaging\build.ps1 -Target server` and asserts `dist/revit-mcp-server.exe` exists and is >5 MB. (Skip on CI; mark `@pytest.mark.build`.)

**Dependencies:** T0.1 (no functional dependency, but same phase).

### T1.2 — Add .gitignore entries

**Files:** `.gitignore` (modify)

**Spec:** Add `packaging/dist/`, `packaging/build/`, `packaging/*.spec.bak`, `*.exe`. Never commit built binaries.

**Acceptance:** `git status` clean after a build.

**Dependencies:** T1.1.

---

## Phase 2 — Tray app

### T2.1 — Implement tray app core

**Files:** `packaging/tray.py` (new)

**Spec:** A PyStray-based system tray app that:
1. On launch, writes/merges `claude_desktop_config.json` (see T2.2).
2. Spawns `revit-mcp-server.exe` (located next to the tray exe, or in `dist/` during dev) as a subprocess with stdio inherited.
3. Polls `http://127.0.0.1:48884/revit_mcp/status/` every 3 s; updates the tray icon green (Routes reachable) / red (unreachable).【turn1search6】【turn1search8】
4. Menu items: **Status** (read-only label), **Restart server**, **Show logs**, **Quit**.
5. On **Quit**: terminate the subprocess cleanly (`proc.terminate()`, wait 2 s, `proc.kill()` if still alive), then exit.
6. On crash of the subprocess: show red icon, append to log, do not auto-restart more than 3 times in 60 s (avoid crash loops).

**Function signatures (guidance):**
```python
def write_claude_config(server_exe: Path) -> None: ...
def routes_alive() -> bool: ...
def start_server(exe: Path, log_path: Path) -> subprocess.Popen: ...
def stop_server(proc: subprocess.Popen) -> None: ...
def make_icon(healthy: bool) -> Image.Image: ...
def main() -> None: ...
```

**Acceptance:**
- `python packaging/tray.py` (with `revit-mcp-server.exe` in `dist/`) launches a tray icon; with Revit+Routes running it goes green within ~5 s.
- Killing the server subprocess manually turns the icon red within ~5 s.
- **Restart server** relaunches cleanly.
- **Show logs** opens the log file in Notepad.
- No console window appears when run as a built exe (PyInstaller `--windowed`).

**Testing:** `tests/test_tray_config.py` — unit-test `write_claude_config()` against a temp `APPDATA`: assert it creates the file with a `revit` key, `command` is absolute, and merging preserves existing `mcpServers` entries. (The tray icon itself is not unit-testable.)

**Dependencies:** T1.1 (needs the server exe to spawn).

### T2.2 — Claude config injector

**Files:** logic inside `packaging/tray.py` (`write_claude_config`)

**Spec:** Writes/merges `%APPDATA%\Claude\claude_desktop_config.json` so the `revit` server entry points at the bundled exe. Schema per FastMCP standard.【turn2fetch1】

**Logic:**
- Target path: `Path(os.environ["APPDATA"]) / "Claude" / "claude_desktop_config.json"`.
- If file exists, parse JSON; if not, start with `{}`.
- Set `config["mcpServers"]["revit"] = {"command": str(server_exe), "args": []}`.
- Preserve any other existing servers.
- Write back atomically (write to `.tmp`, `os.replace`).
- If the file is unwritable (MSIX sandbox — see T2.3), surface a clear error in the log: "Claude config write failed — apply MSIX symlink fix (see installer)."

**Acceptance:**
- After running the tray once, Claude Desktop (restarted) shows the `revit` server with 48 tools.
- Existing MCP servers in the file are preserved.
- A malformed existing file is backed up to `.bak` and overwritten, not crashed on.

**Dependencies:** T2.1.

### T2.3 — MSIX config-path detection (documentation + installer hook)

**Files:** `packaging/tray.py` (detection only), `packaging/installer.iss` (fix — see T3.4)

**Spec:** Claude Desktop on Windows is an MSIX app and may read its config from a virtualized sandbox path rather than `%APPDATA%\Claude\`.【turn2search3】 The tray app cannot fix this (no admin rights); it only **detects** it and logs a warning. The **fix** is applied by the installer (T3.4) which runs with admin rights.

**Detection logic in tray.py:**
- After writing `%APPDATA%\Claude\claude_desktop_config.json`, attempt to read it back.
- Run `Get-AppxPackage -Name Claude` via `subprocess` to detect MSIX install.
- If MSIX is detected AND the config write succeeded but Claude still doesn't see the server (user would report this), log: "Claude Desktop appears to be MSIX-installed. Re-run the installer to apply the config-path symlink fix."

**Acceptance:** Detection runs on every config write; warning is logged, not crashed on. No admin elevation attempted from the tray.

**Dependencies:** T2.2.

### T2.4 — Tray PyInstaller spec

**Files:** `packaging/tray.spec` (new), `packaging/build.ps1` (extend)

**Spec:** Bundle `tray.py` as a windowed single-file exe that embeds `revit-mcp-server.exe` and a default icon set.

**Build command:**
```powershell
pyinstaller --onefile --windowed --name RevitMCP `
  --add-data "dist/revit-mcp-server.exe;." `
  --add-data "icons/green.ico;icons" `
  --add-data "icons/red.ico;icons" `
  --hidden-import pystray._win32 `
  tray.py
```
`--windowed` suppresses the console (critical — architects should never see a terminal).【turn0search4】 The `--add-data` embeds the server exe so the tray can spawn it without a separate install location (though the installer will also place a copy in `%ProgramFiles%`).

**Acceptance:**
- `packaging/dist/RevitMCP.exe` launches with no console window.
- Tray icon appears; green when Routes healthy.
- Spawns the bundled server; Claude Desktop sees the `revit` server.
- `--add-data` paths are OS-correct (`;` separator on Windows, not `:`).

**Dependencies:** T2.1, T2.2, T2.3.

---

## Phase 3 — Installer

### T3.1 — Create Inno Setup script skeleton

**Files:** `packaging/installer.iss` (new)

**Spec:** An Inno Setup script producing `RevitMCP-Setup.exe` that performs a per-machine install (admin) with per-user config writes.【turn0search5】【turn1search11】

**[Setup] essentials:**
```iss
[Setup]
AppName=Revit MCP
AppVersion=1.0.0
AppPublisher=<firm>
DefaultDirName={pf}\RevitMCP
DefaultGroupName=Revit MCP
OutputBaseFilename=RevitMCP-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern
```

**Acceptance:** Script compiles in Inno Setup Studio with no errors.

**Dependencies:** none.

### T3.2 — [Files] section: deploy exes + extension + seed config

**Files:** `packaging/installer.iss`

**Spec:** The installer copies:
- `RevitMCP.exe` → `{app}\RevitMCP.exe`
- `revit-mcp-server.exe` → `{app}\revit-mcp-server.exe`
- The pyRevit extension folder (`mcp-server-for-revit-python.extension/` from the repo) → `{userappdata}\pyRevit\Extensions\mcp-server-for-revit-python.extension\`
- The seed config (T0.1) → `{userappdata}\pyRevit\pyRevit_config.ini` (only if not already present — use `Flags: onlyifdoesntexist` to avoid clobbering a user's custom config).【turn0search6】

**[Files] sketch:**
```iss
[Files]
Source: "dist\RevitMCP.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\revit-mcp-server.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\mcp-server-for-revit-python.extension\*"; DestDir: "{userappdata}\pyRevit\Extensions\mcp-server-for-revit-python.extension"; Flags: recursesubdirs createallsubdirs
Source: "seed\pyRevit_config.ini"; DestDir: "{userappdata}\pyRevit\"; Flags: onlyifdoesntexist
```

**Acceptance:** After install, all four destinations are populated; existing `pyRevit_config.ini` is preserved.

**Dependencies:** T0.1, T1.1, T2.4.

### T3.3 — [INI] section: enforce 127.0.0.1 bind even on existing installs

**Files:** `packaging/installer.iss`

**Spec:** Even if a `pyRevit_config.ini` already exists (T3.2 skipped it), the installer must ensure the `[routes]` section has `server_host = "127.0.0.1"`. Use the `[INI]` section which writes/updates keys without deleting the section.【turn0search5】

```iss
[INI]
Filename: "{userappdata}\pyRevit\pyRevit_config.ini"; Section: "routes"; Key: "server_host"; String: "127.0.0.1"
Filename: "{userappdata}\pyRevit\pyRevit_config.ini"; Section: "routes"; Key: "server_port"; String: "48884"
```

**Acceptance:** After install on a machine with a pre-existing config (with `server_host = "0.0.0.0"`), the value is updated to `127.0.0.1`. Other sections/keys are preserved.

**Dependencies:** T3.2.

### T3.4 — [Run] section: install pyRevit + MSIX symlink fix + launch tray

**Files:** `packaging/installer.iss`, `packaging/fix_claude_msix.ps1` (new helper)

**Spec:** Post-install steps:
1. If pyRevit is not installed (check `HKLM\SOFTWARE\pyRevit` or `C:\Program Files\pyRevit CLI`), run the bundled pyRevit installer silently: `pyRevit_CLI_signed.exe /exenoui /qn`.
2. Run `fix_claude_msix.ps1` (as admin) which:
   - Runs `Get-AppxPackage -Name Claude` to find the package family name + install location.【turn2search3】
   - If found, locates the sandboxed `claude_desktop_config.json` path under the package's `LocalCache\Local\Claude\`.
   - Creates a directory symlink (or copies the file) so the sandboxed path and `%APPDATA%\Claude\` resolve to the same file.
   - If Claude is not MSIX-installed (or not installed), no-op.
3. Launch `RevitMCP.exe` (`Flags: nowait postinstall skipifsilent`).

**[Run] sketch:**
```iss
[Run]
Filename: "{tmp}\pyRevit_CLI_signed.exe"; Parameters: "/exenoui /qn"; \
  StatusMsg: "Installing pyRevit..."; Check: NeedsPyRevit; Flags: waituntilterminated
Filename: "powershell.exe"; Parameters: "-ExecutionPolicy Bypass -File ""{app}\fix_claude_msix.ps1"""; \
  StatusMsg: "Configuring Claude Desktop..."; Flags: waituntilterminated
Filename: "{app}\RevitMCP.exe"; Flags: nowait postinstall skipifsilent
```

`NeedsPyRevit` is a Pascal Script `Check` function in `[Code]` that returns `not RegKeyExists(HKLM, 'SOFTWARE\pyRevit')`.

**Acceptance:**
- On a clean machine, pyRevit gets installed silently.
- On a machine with MSIX Claude, the symlink is created and Claude sees the `revit` server after restart.
- The tray app launches at the end of install.

**Dependencies:** T3.2, T3.3, T2.2.

### T3.5 — [Registry] / [Tasks] autostart

**Files:** `packaging/installer.iss`

**Spec:** Offer an optional (checked by default) task to autostart `RevitMCP.exe` at user login via `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`.

```iss
[Tasks]
Name: "autostart"; Description: "Start Revit MCP when I log in"; GroupDescription: "Options:"; Flags: checkedonce

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "RevitMCP"; ValueData: "{app}\RevitMCP.exe"; Flags: uninsdeletevalue; Tasks: autostart
```

**Acceptance:** With the task checked, after login `RevitMCP.exe` is running. Uninstalling removes the run key.

**Dependencies:** T3.4.

### T3.6 — [Uninstall] clean-up

**Files:** `packaging/installer.iss`

**Spec:** Uninstall removes `{app}` and the autostart key. It must **not** remove pyRevit, the pyRevit extension, or Claude config (those are managed by their own uninstallers / the user). Offer an optional checkbox "Also remove Claude Desktop config entry for revit" which deletes just the `revit` key from `claude_desktop_config.json` via a `[UninstallRun]` PowerShell snippet.

**Acceptance:** Uninstall leaves pyRevit intact; Claude config entry removal is opt-in.

**Dependencies:** T3.5.

### T3.7 — Build script orchestration

**Files:** `packaging/build.ps1` (finalise)

**Spec:** A single PowerShell entry point:
```powershell
# Usage: .\build.ps1 [-SignCert <pfx>] [-SignPwd <pass>]
param([string]$SignCert, [string]$SignPwd)
# 1. uv sync (ensure deps)
# 2. Build server exe (T1.1)
# 3. Build tray exe (T2.4)
# 4. Compile installer (T3.1-T3.6): iscc installer.iss
# 5. Optionally sign Setup.exe + both exes with signtool if -SignCert given
# 6. Output: packaging/dist/RevitMCP-Setup.exe
```

**Acceptance:** `.\packaging\build.ps1` from a clean clone produces `packaging\dist\RevitMCP-Setup.exe` end-to-end. With `-SignCert`, all three exes are signed.

**Dependencies:** T1.1, T2.4, T3.1–T3.6.

---

## Phase 4 — Hardening (GATED: do not start until §10 pilot gate cleared)

### T4.1 — Token authentication on Routes (IronPython)

**Files:** `revit_mcp/_auth.py` (new, IronPython 2.7), `startup.py` (modify to register middleware), `packaging/tray.py` (modify to inject token header on every call)

**Spec:** pyRevit Routes has no auth.【turn2fetch0】 Add a shared-secret check. On tray-app startup, generate a 32-byte token (`os.urandom(32).hex()`), write it to `%APPDATA%\RevitMCP\token` (user-only ACL). The MCP server (`main.py` / `tools/`) reads this token and adds `X-MCP-Token: <token>` to every HTTP request it makes to `:48884`. Every route handler in `revit_mcp/` is wrapped by a decorator that compares the header to the file contents using a constant-time compare.

**IronPython decorator signature (`revit_mcp/_auth.py`):**
```python
# IronPython 2.7 — no f-strings, no yield from
import os, hmac

TOKEN_FILE = os.path.join(os.environ.get('APPDATA', ''), 'RevitMCP', 'token')

def _read_token():
    try:
        with open(TOKEN_FILE, 'r') as f:
            return f.read().strip()
    except IOError:
        return None

def require_token(func):
    def wrapper(request, *args, **kwargs):
        expected = _read_token()
        if not expected:
            return {'error': 'server not initialized'}, 401
        sent = ''
        try:
            sent = request.headers.get('X-MCP-Token', '') or ''
        except Exception:
            sent = ''
        if not hmac.compare_digest(sent, expected):
            return {'error': 'unauthorized'}, 401
        return func(request, *args, **kwargs)
    return wrapper
```

**CPython side (`tools/` base HTTP helper):** add a `TOKEN_FILE` read + `headers={'X-MCP-Token': token}` to every `requests.post`/`get` against `:48884`. Fail fast if the token file is missing.

**Acceptance:**
- Without the tray app having run (no token file), every tool returns `401 unauthorized`.
- With the tray app running, all 48 tools work.
- A request with a wrong token returns 401.
- `get_revit_status` is the **only** route exempt (so the tray's health poll works before token injection) — mark it `@api.route('/status/')` without `@require_token`.

**Testing:** manual per §10. CPython unit test: `tests/test_token_injection.py` asserts the HTTP helper adds the header.

**Dependencies:** pilot gate.

### T4.2 — Audit log

**Files:** `hardening/audit.py` (new, CPython), `tools/` (modify: wrap modify/delete/transform tools)

**Spec:** Every modify/delete/transform/transform_elements/create_* tool call appends a JSONL line to `%APPDATA%\RevitMCP\audit.jsonl`:

```json
{"ts":"2026-06-26T14:03:11Z","user":"<windows-username>","tool":"delete_elements",
 "args":{"element_ids":[12345,12346]},"revit_doc":"ProjA.rvt",
 "transaction_id":"<uuid>","status":"committed","rolled_back":false,
 "affected":[{"id":12345,"type":"OST_Walls","snapshot":{"Level":3,"Length":4500}}]}
```

**Function signature:**
```python
def log_action(tool: str, args: dict, doc_title: str,
               status: str, affected: list[dict] | None = None,
               rolled_back: bool = False) -> None: ...
```

**Acceptance:**
- After any modify tool call, a line exists in `audit.jsonl`.
- The tray app's **Show logs** can optionally render the last 50 entries (extend T2.1 menu).
- File is append-only; rotated at 10 MB to `audit.jsonl.1`.

**Dependencies:** T4.1.

### T4.3 — Dry-run / preview mode

**Files:** `hardening/dryrun.py` (new), `tools/` (modify: add `preview: bool = False` param to modify tools), `revit_mcp/` (modify handlers to support a rolled-back transaction)

**Spec:** When `preview=True`, the route handler runs the logic inside a `Transaction` that is immediately `RollBack()`-ed, and returns the would-be changes (element IDs + before/after param values) instead of committing. The MCP tool's return value clearly states `"preview": true`.

**Acceptance:**
- Calling `delete_elements` with `preview=True` returns the list of elements that would be deleted; the model is unchanged.
- Calling with `preview=False` (default) commits and logs to audit.

**Dependencies:** T4.2.

### T4.4 — Concurrency lock

**Files:** `tools/` (modify the base HTTP-call helper)

**Spec:** The Revit API is single-threaded; pyRevit Routes serializes, but Claude can fire parallel tool calls. Wrap the HTTP-to-Routes call in a `threading.Lock` (module-level) so only one Revit operation runs at a time. Queue others with a 30 s timeout; on timeout return a structured "Revit busy" error.

**Acceptance:** 5 concurrent tool calls do not produce "transaction already open" errors; they serialize.

**Dependencies:** T4.1.

---

## Phase 5 — Custom architect-facing tools (GATED behind Phase 4)

### T5.1 — `create_sheets_batch`

**Files:** `revit_mcp/sheets.py` (new, IronPython), `tools/sheets_tools.py` (new, CPython), `startup.py` (register route), `tools/__init__.py` (register tool)

**Spec:** Tool accepts a list of sheet specs `[{number, name, titleblock_family, titleblock_type, discipline}]` and creates them via `ViewSheet.Create`. Returns `{created: [...], failed: [...]}`. Reuse existing `get_element_id_value` / `make_element_id` helpers for all ElementId ops. Units n/a (sheets are dimensionless).

**MCP tool signature (guidance):**
```python
@mcp.tool()
def create_sheets_batch(sheets: list[dict]) -> dict:
    """Create multiple sheets at once. Each sheet dict has:
    number (str), name (str), titleblock_family (str), titleblock_type (str), discipline (str, optional)."""
```

**Acceptance:** On a test model, passing 5 sheet specs creates 5 sheets with correct numbers/names/titleblocks. Audit log records the action.

**Dependencies:** T4.1, T4.2.

### T5.2 — `purge_families_deep`

**Files:** `revit_mcp/purge.py` (new), `tools/purge_tools.py` (new), registrations.

**Spec:** Opens each loaded family document (`doc.EditFamily(famSym.Family)`), runs `PurgeUnused` on the family doc, saves and reloads. Returns per-family before/after file sizes. This goes beyond Revit's built-in Purge Unused which skips in-family assets.【turn5search11】【turn5search12】 (See manual list for the source verification — this is a known community pattern.)

**Acceptance:** On a test model with bloated families, total file size decreases; audit log records which families were touched.

**Dependencies:** T5.1.

### T5.3 — Worksharing-aware modify wrappers

**Files:** `revit_mcp/workshare.py` (new), modify existing modify/delete/transform route handlers to call it.

**Spec:** Before any modify transaction, for each target ElementId:
1. `WorksharingUtils.GetCheckoutStatus(doc, eid)` — if `OwnedByOthers`, attempt `WorksharingUtils.CheckoutElements(doc, [eid])`.【turn1search5】【turn1search6】
2. If checkout fails, return a structured error `{checked_out_by: "<user>", element_id: <id>}` and skip — do not crash the whole batch.

**Acceptance:** On a workshared central model with an element owned by another user, the tool returns a clear error listing the owner instead of an opaque transaction failure.

**Dependencies:** T5.1.

### T5.4 — `apply_view_template_batch`, `copy_view_filters`, `batch_shared_parameters`

**Files:** `revit_mcp/view_templates.py`, `revit_mcp/view_filters.py`, `revit_mcp/params.py` (new), corresponding `tools/` definitions.

**Spec:** Three more tools per the Part 2 roadmap. Each follows the same 2-file + 2-registration pattern (route handler in IronPython, tool def in CPython).【turn0search15】【turn5search6】【turn1search9】

**Acceptance:** Each tool has a documented test scenario in `tests/test_<tool>.py` (CPython schema validation) and a manual test step in §10.

**Dependencies:** T5.3.

---

## 7. Definition of done (per task)

- Code committed on a feature branch, PR opened.
- `pytest` passes (CPython tests).
- IronPython modules: manually verified per §10.
- No new linting errors (`ruff check .`).
- `.gitignore` updated if new artifact types are produced.
- CHANGELOG entry added.

## 8. Build & test commands (canonical)

```powershell
# Dev install
uv sync
# Run server (dev)
uv run main.py
# Run tests (CPython)
uv run pytest
# Lint
uv run ruff check .
# Build everything
.\packaging\build.ps1
# Inspect the built server
mcp dev packaging\dist\revit-mcp-server.exe
```

## 9. Testing & verification protocol

**CPython unit tests** (automated, in `tests/`):
- Config writing/merging (T2.2)
- Token injection (T4.1)
- Audit log format (T4.2)
- Dry-run flag propagation (T4.3)
- Concurrency lock behaviour (T4.4)
- New tool schema validation (T5.x)

**IronPython route handlers** (manual — see manual task list T-M4):
- Each new route is curl-tested against `http://127.0.0.1:48884/revit_mcp/<route>/` with Revit open.
- Auth header tested present/absent/wrong.

**End-to-end (manual — T-M5):**
- Install `RevitMCP-Setup.exe` on a clean VM.
- Open Revit → green tray icon within 5 s.
- Open Claude Desktop → `revit` server shows 48 tools.
- Call `get_revit_status` → returns the open model name.
- Call a modify tool (e.g. `color_splash`) → model changes, audit line written.

## 10. Phase gates

| Gate | Condition to clear | Who |
|------|-------------------|-----|
| G1 — Build green | `build.ps1` produces `RevitMCP-Setup.exe` end-to-end on a clean dev box | Codex |
| G2 — Inspector green | `mcp dev dist/revit-mcp-server.exe` connects and `get_revit_status` works with Revit open | Codex + user (manual T-M3) |
| G3 — Pilot gate | 2–3 architects use the installed app for 3 working days with no data-loss incidents and ≥1 successful real task each | User (manual T-M6) |
| G4 — Harden gate | Phase 4 complete, audit log verifiable on a workshared model | Codex + user |

Codex should stop after Phase 3, run G1 + G2, and report `READY FOR PILOT`. Do not begin Phase 4 until the user confirms G3 is cleared.

## 11. Open questions for the maintainer (Codex: do not guess — ask)

1. Code-signing certificate: do we have one? (Affects T3.7 signing step.) If not, exes will show SmartScreen warnings.
2. pyRevit installer source: should the installer download the latest pyRevit at install time, or bundle a pinned version? (Bundling is more reproducible; downloading is smaller.)
3. Firm name + publisher string for `[Setup]`.
4. Is there an internal Git/network share for the pyRevit extension, or is the extension bundled in the installer (current spec assumes bundled)?
5. Target Revit versions for the pilot (affects which pyRevit build to bundle — 2027 needs a .NET 10 pyRevit build).【turn0search8】

## 12. Change log for this spec

- v1.0 — initial spec covering Phases 0–5 with gating.
