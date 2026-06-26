$ErrorActionPreference = "Stop"

$configPath = Join-Path $env:APPDATA "Claude\claude_desktop_config.json"
if (-not (Test-Path $configPath)) {
    exit 0
}

try {
    $json = Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json
}
catch {
    Copy-Item -LiteralPath $configPath -Destination ($configPath + ".bak") -Force
    "{}" | Set-Content -LiteralPath $configPath -Encoding UTF8
    exit 0
}

if ($json.mcpServers -and $json.mcpServers.PSObject.Properties.Name -contains "revit") {
    $json.mcpServers.PSObject.Properties.Remove("revit")
    $json | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath $configPath -Encoding UTF8
}
