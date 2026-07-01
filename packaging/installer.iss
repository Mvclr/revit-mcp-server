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
Source: "..\revit_mcp\*"; DestDir: "{userappdata}\pyRevit\Extensions\mcp-server-for-revit-python.extension\revit_mcp"; Excludes: "__pycache__\*,*.pyc"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "{#PyRevitInstaller}"; DestDir: "{tmp}"; DestName: "pyRevit_CLI_signed.exe"; Flags: deleteafterinstall

[INI]
Filename: "{userappdata}\pyRevit\pyRevit_config.ini"; Section: "routes"; Key: "server_host"; String: "127.0.0.1"
Filename: "{userappdata}\pyRevit\pyRevit_config.ini"; Section: "routes"; Key: "server_port"; String: "48884"

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "RevitMCP"; ValueData: "{app}\RevitMCP.exe"; Flags: uninsdeletevalue; Tasks: autostart
Root: HKCU; Subkey: "Software\RevitMCP"; ValueType: string; ValueName: "AIClient"; ValueData: "gpt"; Flags: uninsdeletevalue; Check: IsGPTMode
Root: HKCU; Subkey: "Software\RevitMCP"; ValueType: string; ValueName: "AIClient"; ValueData: "claude"; Flags: uninsdeletevalue; Check: IsClaudeMode
Root: HKCU; Subkey: "Software\RevitMCP"; ValueType: string; ValueName: "InstallModeVersion"; ValueData: "1"; Flags: uninsdeletevalue

[Run]
Filename: "{tmp}\pyRevit_CLI_signed.exe"; Parameters: "/exenoui /qn"; StatusMsg: "Installing pyRevit..."; Check: NeedsPyRevit; Flags: waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\fix_claude_msix.ps1"""; StatusMsg: "Configuring Claude Desktop..."; Check: IsClaudeMode; Flags: waituntilterminated
Filename: "{app}\RevitMCP.exe"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\remove_claude_revit_config.ps1"""; Flags: runhidden; Check: ShouldRemoveClaudeConfig

[Code]
var
  RemoveClaudeConfig: Boolean;
  AIChoicePage: TWizardPage;
  HeaderPanel: TPanel;
  GPTPanel: TPanel;
  ClaudePanel: TPanel;
  GPTOption: TNewRadioButton;
  ClaudeOption: TNewRadioButton;

const
  ColorAccent = $006D7500;
  ColorHighlight = $0095D286;
  ColorHeader = $003F2E0C;
  ColorSoftBackground = $00E8DCC9;
  ColorDarkText = $00593818;
  ColorCard = $00FFFFFF;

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

function IsGPTMode: Boolean;
begin
  Result := True;
  if GPTOption <> nil then
    Result := GPTOption.Checked;
end;

function IsClaudeMode: Boolean;
begin
  Result := False;
  if ClaudeOption <> nil then
    Result := ClaudeOption.Checked;
end;

procedure UpdateAIChoiceCards();
begin
  if GPTOption.Checked then
  begin
    GPTPanel.Color := ColorHighlight;
    ClaudePanel.Color := ColorCard;
  end
  else
  begin
    GPTPanel.Color := ColorCard;
    ClaudePanel.Color := ColorHighlight;
  end;
end;

procedure AIChoiceChanged(Sender: TObject);
begin
  if Sender = GPTOption then
  begin
    GPTOption.Checked := True;
    ClaudeOption.Checked := False;
  end
  else if Sender = ClaudeOption then
  begin
    GPTOption.Checked := False;
    ClaudeOption.Checked := True;
  end;
  UpdateAIChoiceCards();
end;

procedure AddCardText(ParentPanel: TPanel; Left, Top: Integer; Text: String; Bold: Boolean; FontSize: Integer);
var
  LabelControl: TNewStaticText;
begin
  LabelControl := TNewStaticText.Create(ParentPanel);
  LabelControl.Parent := ParentPanel;
  LabelControl.Left := Left;
  LabelControl.Top := Top;
  LabelControl.Width := ParentPanel.Width - Left - 16;
  LabelControl.Height := 18;
  LabelControl.Caption := Text;
  LabelControl.Font.Color := ColorDarkText;
  LabelControl.Font.Size := FontSize;
  LabelControl.Font.Style := [];
  if Bold then
    LabelControl.Font.Style := [fsBold];
end;

procedure InitializeWizard();
var
  HeaderTitle: TNewStaticText;
  HeaderSubtitle: TNewStaticText;
  RecommendedLabel: TNewStaticText;
begin
  AIChoicePage := CreateCustomPage(
    wpSelectTasks,
    'Choose your AI client',
    'Revit MCP will configure itself for this connection mode.'
  );
  AIChoicePage.Surface.Color := ColorSoftBackground;

  HeaderPanel := TPanel.Create(AIChoicePage);
  HeaderPanel.Parent := AIChoicePage.Surface;
  HeaderPanel.Left := 0;
  HeaderPanel.Top := 0;
  HeaderPanel.Width := AIChoicePage.Surface.Width;
  HeaderPanel.Height := 72;
  HeaderPanel.Color := ColorHeader;
  HeaderPanel.BevelOuter := bvNone;

  HeaderTitle := TNewStaticText.Create(HeaderPanel);
  HeaderTitle.Parent := HeaderPanel;
  HeaderTitle.Left := 16;
  HeaderTitle.Top := 12;
  HeaderTitle.Width := HeaderPanel.Width - 32;
  HeaderTitle.Height := 24;
  HeaderTitle.Caption := 'Choose your AI client';
  HeaderTitle.Font.Color := clWhite;
  HeaderTitle.Font.Size := 13;
  HeaderTitle.Font.Style := [fsBold];

  HeaderSubtitle := TNewStaticText.Create(HeaderPanel);
  HeaderSubtitle.Parent := HeaderPanel;
  HeaderSubtitle.Left := 16;
  HeaderSubtitle.Top := 42;
  HeaderSubtitle.Width := HeaderPanel.Width - 32;
  HeaderSubtitle.Height := 18;
  HeaderSubtitle.Caption := 'Revit MCP will configure itself for this connection mode.';
  HeaderSubtitle.Font.Color := ColorSoftBackground;
  HeaderSubtitle.Font.Size := 9;

  GPTPanel := TPanel.Create(AIChoicePage);
  GPTPanel.Parent := AIChoicePage.Surface;
  GPTPanel.Left := 16;
  GPTPanel.Top := 92;
  GPTPanel.Width := AIChoicePage.Surface.Width - 32;
  GPTPanel.Height := 96;
  GPTPanel.BevelOuter := bvRaised;

  GPTOption := TNewRadioButton.Create(GPTPanel);
  GPTOption.Parent := GPTPanel;
  GPTOption.Left := 16;
  GPTOption.Top := 14;
  GPTOption.Width := 220;
  GPTOption.Height := 18;
  GPTOption.Caption := 'GPT / ChatGPT';
  GPTOption.Checked := True;
  GPTOption.Font.Color := ColorDarkText;
  GPTOption.Font.Style := [fsBold];
  GPTOption.OnClick := @AIChoiceChanged;

  RecommendedLabel := TNewStaticText.Create(GPTPanel);
  RecommendedLabel.Parent := GPTPanel;
  RecommendedLabel.Left := 236;
  RecommendedLabel.Top := 14;
  RecommendedLabel.Width := 120;
  RecommendedLabel.Height := 18;
  RecommendedLabel.Caption := 'Recommended';
  RecommendedLabel.Font.Color := ColorAccent;
  RecommendedLabel.Font.Style := [fsBold];

  AddCardText(GPTPanel, 36, 42, 'Starts local HTTP MCP mode with the GPT-safe tool profile.', False, 8);
  AddCardText(GPTPanel, 36, 64, 'Endpoint: http://localhost:8000/mcp', False, 8);

  ClaudePanel := TPanel.Create(AIChoicePage);
  ClaudePanel.Parent := AIChoicePage.Surface;
  ClaudePanel.Left := 16;
  ClaudePanel.Top := 204;
  ClaudePanel.Width := AIChoicePage.Surface.Width - 32;
  ClaudePanel.Height := 96;
  ClaudePanel.BevelOuter := bvRaised;

  ClaudeOption := TNewRadioButton.Create(ClaudePanel);
  ClaudeOption.Parent := ClaudePanel;
  ClaudeOption.Left := 16;
  ClaudeOption.Top := 14;
  ClaudeOption.Width := 220;
  ClaudeOption.Height := 18;
  ClaudeOption.Caption := 'Claude Desktop';
  ClaudeOption.Font.Color := ColorDarkText;
  ClaudeOption.Font.Style := [fsBold];
  ClaudeOption.OnClick := @AIChoiceChanged;

  AddCardText(ClaudePanel, 36, 42, 'Writes Claude Desktop MCP config and applies the MSIX fix.', False, 8);
  AddCardText(ClaudePanel, 36, 64, 'Claude launches the MCP server through stdio.', False, 8);

  UpdateAIChoiceCards();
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
