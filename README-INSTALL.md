## Revit MCP 1.0.0

### Install
1. Download `RevitMCP-Setup.exe`.
2. Run it as administrator.
3. On the **Choose your AI client** page, select:
   - **GPT / ChatGPT** to run the tray app in local HTTP mode.
   - **Claude Desktop** to write Claude Desktop MCP config.
4. Open or restart Revit.
5. Start the Revit MCP tray app if it is not already running.
6. For GPT/ChatGPT, connect to the local MCP endpoint exposed by the app:
   `http://localhost:8000/mcp`
7. For Claude Desktop, restart Claude and look for the `revit` MCP tools.

### Requirements
- Windows x64
- Autodesk Revit 2024-2027
- GPT/ChatGPT or another MCP-compatible client
- Internet not required during install

### Notes
- GPT / ChatGPT is the default installer choice and starts the tray server with:
  `--streamable-http --profile gpt-safe`.
- ChatGPT cloud connections may require an HTTPS tunnel to reach the local MCP endpoint.
- Claude Desktop mode writes local Claude config and does not start a separate HTTP MCP server.
- The installer bundles a pinned pyRevit version.
- Revit MCP runs locally and configures pyRevit Routes to bind to `127.0.0.1`.
- If Windows SmartScreen appears, choose "More info" then "Run anyway" unless the installer is code-signed.
