$ErrorActionPreference = "Stop"

$appx = Get-AppxPackage -Name Claude -ErrorAction SilentlyContinue
if (-not $appx) {
    Write-Host "Claude MSIX package not found; no config-path fix needed."
    exit 0
}

$roamingClaude = Join-Path $env:APPDATA "Claude"
$roamingConfig = Join-Path $roamingClaude "claude_desktop_config.json"
$packageRoot = Join-Path $env:LOCALAPPDATA ("Packages\" + $appx.PackageFamilyName)
$sandboxClaude = Join-Path $packageRoot "LocalCache\Local\Claude"
$sandboxConfig = Join-Path $sandboxClaude "claude_desktop_config.json"

New-Item -ItemType Directory -Force -Path $roamingClaude | Out-Null
New-Item -ItemType Directory -Force -Path $sandboxClaude | Out-Null

if (-not (Test-Path $roamingConfig)) {
    "{}" | Set-Content -Path $roamingConfig -Encoding UTF8
}

if (Test-Path $sandboxConfig) {
    $item = Get-Item -LiteralPath $sandboxConfig -Force
    if ($item.LinkType -eq "SymbolicLink") {
        Write-Host "Claude MSIX config symlink already exists."
        exit 0
    }
    Copy-Item -LiteralPath $sandboxConfig -Destination ($sandboxConfig + ".bak") -Force
    Remove-Item -LiteralPath $sandboxConfig -Force
}

try {
    New-Item -ItemType SymbolicLink -Path $sandboxConfig -Target $roamingConfig | Out-Null
    Write-Host "Claude MSIX config symlink created."
}
catch {
    Copy-Item -LiteralPath $roamingConfig -Destination $sandboxConfig -Force
    Write-Warning "Could not create symlink; copied Claude config instead. $_"
}
