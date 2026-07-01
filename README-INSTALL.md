## Revit MCP 1.0.0

### Install
1. Download `RevitMCP-Setup.exe`.
2. Run it as administrator.
3. Open Revit.
4. Start the Revit MCP tray app if it is not already running.
5. For GPT/ChatGPT, connect to the local MCP endpoint exposed by the app:
   `http://localhost:8000/mcp`
6. For Claude Desktop, restart Claude and look for the `revit` MCP tools.

### Requirements
- Windows x64
- Autodesk Revit 2024-2027
- GPT/ChatGPT or another MCP-compatible client
- Internet not required during install

### Notes
- This release defaults the tray server to GPT-safe HTTP mode:
  `--streamable-http --profile gpt-safe`.
- A first-run Claude/GPT choice screen is planned for a later release.
- The installer bundles a pinned pyRevit version.
- Revit MCP runs locally and configures pyRevit Routes to bind to `127.0.0.1`.
- If Windows SmartScreen appears, choose "More info" then "Run anyway" unless the installer is code-signed.
