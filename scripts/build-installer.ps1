param(
    [switch]$SkipRuntime
)

$ErrorActionPreference = "Stop"

function Get-Sha256([string]$Path) {
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        return [System.BitConverter]::ToString($sha256.ComputeHash($stream)).Replace("-", "")
    }
    finally {
        $stream.Dispose()
        $sha256.Dispose()
    }
}

$projectDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$workspaceDir = (Resolve-Path (Join-Path $projectDir "..")).Path
$repositoryMediaDir = Join-Path $projectDir "mediacrawler"
$mediaDir = if (Test-Path -LiteralPath (Join-Path $repositoryMediaDir "pyproject.toml")) {
    $repositoryMediaDir
} else {
    Join-Path $workspaceDir "mediacrawler"
}
$resourcesDir = Join-Path $projectDir "src-tauri\resources"
$backendExe = Join-Path $resourcesDir "backend\crawler-backend.exe"
$browserDir = Join-Path $resourcesDir "playwright"
$nodeDir = Join-Path $resourcesDir "node"
$modelDir = Join-Path $resourcesDir "semantic-model"

Push-Location $projectDir
try {
    if (-not $SkipRuntime) {
        & (Join-Path $PSScriptRoot "build-sidecar.ps1")
        if ($LASTEXITCODE -ne 0) { throw "Failed to build the private runtime" }
    }

    & pnpm install --frozen-lockfile
    if ($LASTEXITCODE -ne 0) { throw "Failed to install frontend dependencies" }

    Push-Location $mediaDir
    try {
        & uv run pytest tests/test_analyze_comments.py -q
        if ($LASTEXITCODE -ne 0) { throw "Python tests failed" }
    }
    finally {
        Pop-Location
    }

    & pnpm lint
    if ($LASTEXITCODE -ne 0) { throw "Frontend or Rust lint failed" }

    & cargo test --manifest-path "src-tauri\Cargo.toml"
    if ($LASTEXITCODE -ne 0) { throw "Rust tests failed" }

    if (-not (Test-Path -LiteralPath $backendExe -PathType Leaf)) {
        throw "Bundled Python backend is missing"
    }
    if (-not (Get-ChildItem -LiteralPath $browserDir -Filter "chrome.exe" -Recurse -File | Select-Object -First 1)) {
        throw "Bundled Chromium is missing"
    }
    if (-not (Test-Path -LiteralPath (Join-Path $nodeDir "node.exe") -PathType Leaf)) {
        throw "Bundled Node.js is missing"
    }
    $modelFile = Get-ChildItem -LiteralPath $modelDir -Filter "model_optimized.onnx" -Recurse -File | Select-Object -First 1
    if (-not $modelFile) {
        throw "Bundled semantic model is missing"
    }

    $healthRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("longhuguzhai-build-health-" + [guid]::NewGuid().ToString("N"))
    $healthData = Join-Path $healthRoot "data"
    $healthProfiles = Join-Path $healthRoot "profiles"
    $healthCache = Join-Path $healthRoot "cache"
    $healthTemp = Join-Path $healthRoot "temp"
    try {
        # Windows PowerShell 5 promotes any native stderr line to an ErrorRecord
        # when ErrorActionPreference is Stop. Matplotlib logs its first-run font
        # cache message to stderr, so capture the process exit code explicitly.
        $previousErrorActionPreference = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        try {
            $healthOutput = & $backendExe health `
                --data-dir $healthData `
                --profile-dir $healthProfiles `
                --cache-dir $healthCache `
                --temp-dir $healthTemp `
                --browser-dir $browserDir `
                --node-dir $nodeDir `
                --model-dir $modelDir 2>&1
            $healthExitCode = $LASTEXITCODE
        }
        finally {
            $ErrorActionPreference = $previousErrorActionPreference
        }
        if ($healthExitCode -ne 0) {
            throw "Bundled backend health check failed: $($healthOutput -join [Environment]::NewLine)"
        }
        $healthJson = $healthOutput `
            | ForEach-Object { $_.ToString().Trim() } `
            | Where-Object { $_.StartsWith("{") } `
            | Select-Object -Last 1
        if (-not $healthJson) { throw "Bundled backend health output did not contain JSON" }
        $health = $healthJson | ConvertFrom-Json
        if (-not $health.ready -or -not $health.semanticModelReady) {
            throw "Bundled backend or semantic model is not ready"
        }
    }
    finally {
        if (Test-Path -LiteralPath $healthRoot) {
            Remove-Item -LiteralPath $healthRoot -Recurse -Force
        }
    }

    & pnpm tauri build --bundles nsis
    if ($LASTEXITCODE -ne 0) { throw "Tauri installer build failed" }

    $bundleDir = Join-Path $projectDir "src-tauri\target\release\bundle\nsis"
    $installer = Get-ChildItem -LiteralPath $bundleDir -Filter "*-setup.exe" -File `
        | Sort-Object LastWriteTime -Descending `
        | Select-Object -First 1
    if (-not $installer) { throw "NSIS installer was not generated" }
    $hash = Get-Sha256 $installer.FullName
    # Preserve the Chinese installer filename so the checksum file is usable beside the NSIS asset.
    "$hash  $($installer.Name)" | Set-Content -LiteralPath (Join-Path $bundleDir "SHA256SUMS.txt") -Encoding utf8
}
finally {
    Pop-Location
}

Write-Host "Installer output: $projectDir\src-tauri\target\release\bundle\nsis"
