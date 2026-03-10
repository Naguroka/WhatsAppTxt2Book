param(
    [switch]$InstallOnly,
    [switch]$SkipLaunch
)

$ErrorActionPreference = 'Stop'

$didPushLocation = $false

function Write-Status {
    param(
        [string]$Message,
        [ConsoleColor]$Color = [ConsoleColor]::Cyan
    )
    try {
        $original = $Host.UI.RawUI.ForegroundColor
        $Host.UI.RawUI.ForegroundColor = $Color
        Write-Host "[run-web-console] $Message"
    } catch {
        Write-Host "[run-web-console] $Message"
    } finally {
        try { $Host.UI.RawUI.ForegroundColor = $original } catch { }
    }
}

try {
    $scriptPath = $MyInvocation.MyCommand.Path
    if (-not $scriptPath) {
        throw 'Unable to resolve script path. Save this script to disk before running it.'
    }

    $scriptDir = Split-Path -Parent $scriptPath
    $rootDir = Resolve-Path (Join-Path $scriptDir '.')
    $webDir = Join-Path $rootDir 'web'

    if (-not (Test-Path $webDir)) {
        throw "Unable to locate web directory at '$webDir'."
    }

    $programRoots = @()
    if ($env:ProgramFiles) {
        $programRoots += $env:ProgramFiles
    }
    $pf86 = ${env:ProgramFiles(x86)}
    if ($pf86) {
        $programRoots += $pf86
    }

    $nodeCandidates = @()
    foreach ($root in $programRoots) {
        $candidate = Join-Path $root 'nodejs'
        if (Test-Path (Join-Path $candidate 'npm.cmd')) {
            $nodeCandidates += $candidate
        }
    }

    foreach ($candidate in $nodeCandidates) {
        if ($env:PATH.Split([IO.Path]::PathSeparator) -notcontains $candidate) {
            $env:PATH = "$candidate$([IO.Path]::PathSeparator)$env:PATH"
        }
    }

    $npm = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $npm) {
        throw 'npm is not available on PATH. Install Node.js or update PATH before rerunning.'
    }

    Push-Location $webDir
    $didPushLocation = $true

    if (-not (Test-Path 'package.json')) {
        throw "package.json not found in '$webDir'."
    }

    if (-not (Test-Path 'node_modules')) {
        Write-Status 'Installing npm dependencies...'
        & npm.cmd install
    } elseif ($InstallOnly) {
        Write-Status 'node_modules already present; skipping npm install.' -Color Green
    }

    if ($InstallOnly) {
        Write-Status 'Install-only mode complete.' -Color Green
        return
    }

    if (-not $SkipLaunch) {
        Write-Status 'Launching Vite dev server (Ctrl+C to exit)...' -Color Green
        & npm.cmd run dev
    } else {
        Write-Status 'SkipLaunch flag set; not starting dev server.' -Color Yellow
    }
}
catch {
    Write-Status $_.Exception.Message [ConsoleColor]::Red
    throw
}
finally {
    if ($didPushLocation) {
        try { Pop-Location } catch { }
    }
}

