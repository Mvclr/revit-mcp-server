param(
    [ValidateSet("all", "server", "tray", "installer")]
    [string]$Target = "all",
    [string]$SignCert,
    [string]$SignPwd
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = Resolve-Path (Join-Path $ScriptDir "..")
$DistDir = Join-Path $ScriptDir "dist"
$BuildDir = Join-Path $ScriptDir "build"
$VendorDir = Join-Path $ScriptDir "vendor"
$PyRevitPinPath = Join-Path $VendorDir "pyrevit-pinned.json"

function Invoke-FromPackaging {
    param([scriptblock]$Command)
    Push-Location $ScriptDir
    try {
        & $Command
    }
    finally {
        Pop-Location
    }
}

function Build-Server {
    Invoke-FromPackaging {
        pyinstaller --clean --noconfirm server.spec --distpath $DistDir --workpath $BuildDir
    }
}

function Build-Tray {
    $ServerExe = Join-Path $DistDir "revit-mcp-server.exe"
    if (-not (Test-Path $ServerExe)) {
        throw "Server executable is required before building tray: $ServerExe"
    }
    Invoke-FromPackaging {
        pyinstaller --clean --noconfirm tray.spec --distpath $DistDir --workpath $BuildDir
    }
}

function Get-PinnedPyRevitInstaller {
    if (-not (Test-Path $PyRevitPinPath)) {
        throw "Pinned pyRevit manifest is missing: $PyRevitPinPath"
    }

    $Pin = Get-Content -Raw -LiteralPath $PyRevitPinPath | ConvertFrom-Json
    if (-not $Pin.file -or -not $Pin.sha256 -or -not $Pin.version) {
        throw "Pinned pyRevit manifest must define version, file, and sha256."
    }
    if ($Pin.sha256 -eq "REPLACE_WITH_SHA256_OF_PINNED_INSTALLER" -or $Pin.version -eq "PINNED_BY_RELEASE_ENGINEER") {
        throw "Pinned pyRevit manifest still contains placeholder values: $PyRevitPinPath"
    }

    $InstallerPath = Join-Path $VendorDir $Pin.file
    if (-not (Test-Path $InstallerPath)) {
        throw "Pinned pyRevit installer is missing: $InstallerPath"
    }

    $ActualHash = (Get-FileHash -LiteralPath $InstallerPath -Algorithm SHA256).Hash.ToUpperInvariant()
    $ExpectedHash = ([string]$Pin.sha256).ToUpperInvariant()
    if ($ActualHash -ne $ExpectedHash) {
        throw "Pinned pyRevit installer hash mismatch. Expected $ExpectedHash but got $ActualHash."
    }

    Write-Host "Using pinned pyRevit $($Pin.version): $InstallerPath"
    return (Resolve-Path $InstallerPath).Path
}

function Build-Installer {
    $Iscc = Get-Command iscc -ErrorAction SilentlyContinue
    if (-not $Iscc) {
        throw "Inno Setup compiler 'iscc' was not found on PATH."
    }

    $PinnedInstaller = Get-PinnedPyRevitInstaller
    $Defines = @("/DPyRevitInstaller=$PinnedInstaller")

    Invoke-FromPackaging {
        & $($Iscc.Source) @Defines "installer.iss"
    }
}

function Sign-FileIfRequested {
    param([string]$Path)
    if (-not $SignCert) {
        return
    }
    if (-not (Test-Path $Path)) {
        throw "Cannot sign missing file: $Path"
    }
    $Signtool = Get-Command signtool -ErrorAction SilentlyContinue
    if (-not $Signtool) {
        throw "signtool was not found on PATH."
    }
    & $($Signtool.Source) sign /fd SHA256 /f $SignCert /p $SignPwd /tr http://timestamp.digicert.com /td SHA256 $Path
}

Push-Location $RepoRoot
try {
    uv sync
}
finally {
    Pop-Location
}

New-Item -ItemType Directory -Force -Path $DistDir | Out-Null

if ($Target -in @("all", "server")) {
    Build-Server
}

if ($Target -in @("all", "tray")) {
    Build-Tray
}

if ($Target -in @("all", "installer")) {
    Build-Installer
}

Sign-FileIfRequested (Join-Path $DistDir "revit-mcp-server.exe")
Sign-FileIfRequested (Join-Path $DistDir "RevitMCP.exe")
Sign-FileIfRequested (Join-Path $DistDir "RevitMCP-Setup.exe")

Write-Host "Build outputs are in $DistDir"
