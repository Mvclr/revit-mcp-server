#define AppVersion "1.0.0"

[Setup]
AppName=Revit MCP
AppVersion={#AppVersion}
AppPublisher=Revit MCP Maintainers
DefaultDirName={autopf}\RevitMCP
DefaultGroupName=Revit MCP
OutputDir=dist
OutputBaseFilename=RevitMCP-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=admin
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
WizardStyle=modern

[Tasks]
Name: "autostart"; Description: "Start Revit MCP when I log in"; GroupDescription: "Options:"; Flags: checkedonce

[Files]
Source: "dist\RevitMCP.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "dist\revit-mcp-server.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "fix_claude_msix.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "remove_claude_revit_config.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "seed\pyRevit_config.ini"; DestDir: "{userappdata}\pyRevit"; Flags: onlyifdoesntexist
Source: "..\extension.json"; DestDir: "{userappdata}\pyRevit\Extensions\mcp-server-for-revit-python.extension"; Flags: ignoreversion
Source: "..\startup.py"; DestDir: "{userappdata}\pyRevit\Extensions\mcp-server-for-revit-python.extension"; Flags: ignoreversion
Source: "..\revit_mcp\*"; DestDir: "{userappdata}\pyRevit\Extensions\mcp-server-for-revit-python.extension\revit_mcp"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#PyRevitInstaller}"; DestDir: "{tmp}"; DestName: "pyRevit_CLI_signed.exe"; Flags: deleteafterinstall

[INI]
Filename: "{userappdata}\pyRevit\pyRevit_config.ini"; Section: "routes"; Key: "server_host"; String: "127.0.0.1"
Filename: "{userappdata}\pyRevit\pyRevit_config.ini"; Section: "routes"; Key: "server_port"; String: "48884"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "RevitMCP"; ValueData: "{app}\RevitMCP.exe"; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{tmp}\pyRevit_CLI_signed.exe"; Parameters: "/exenoui /qn"; StatusMsg: "Installing pyRevit..."; Check: NeedsPyRevit; Flags: waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\fix_claude_msix.ps1"""; StatusMsg: "Configuring Claude Desktop..."; Flags: waituntilterminated
Filename: "{app}\RevitMCP.exe"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\remove_claude_revit_config.ps1"""; Flags: runhidden; Check: ShouldRemoveClaudeConfig

[Code]
var
  RemoveClaudeConfig: Boolean;

function NeedsPyRevit: Boolean;
begin
  Result :=
    (not RegKeyExists(HKLM, 'SOFTWARE\pyRevit')) and
    (not DirExists(ExpandConstant('{autopf}\pyRevit CLI')));
end;

function ShouldRemoveClaudeConfig: Boolean;
begin
  Result := RemoveClaudeConfig;
end;

function InitializeUninstall(): Boolean;
begin
  RemoveClaudeConfig :=
    SuppressibleMsgBox(
      'Also remove the "revit" entry from Claude Desktop config?',
      mbConfirmation,
      MB_YESNO,
      IDNO
    ) = IDYES;
  Result := True;
end;
