param(
    [string]$NodeVersion = "v24.20.0",
    [switch]$SkipBackend,
    [switch]$SkipBrowser,
    [switch]$SkipNode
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
$backendDir = Join-Path $resourcesDir "backend"
$browserDir = Join-Path $resourcesDir "playwright"
$modelDir = Join-Path $resourcesDir "semantic-model"
$modelCacheDir = Join-Path $modelDir "fastembed"
$nodeDir = Join-Path $resourcesDir "node"
$workDir = Join-Path $projectDir ".build\pyinstaller"
$specFile = Join-Path $projectDir "python-sidecar\crawler-backend.spec"

if (-not (Test-Path -LiteralPath (Join-Path $mediaDir "pyproject.toml"))) {
    throw "MediaCrawler project was not found: $mediaDir"
}

New-Item -ItemType Directory -Force -Path $resourcesDir | Out-Null
if (-not $SkipBackend) {
    New-Item -ItemType Directory -Force -Path $workDir | Out-Null

    if (Test-Path -LiteralPath $backendDir) {
        $resolvedBackend = (Resolve-Path -LiteralPath $backendDir).Path
        if (-not $resolvedBackend.StartsWith($resourcesDir, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "Refusing to clean a path outside the resource directory: $resolvedBackend"
        }
        Remove-Item -LiteralPath $resolvedBackend -Recurse -Force
    }
}

Push-Location $mediaDir
try {
    & uv sync --frozen
    if ($LASTEXITCODE -ne 0) { throw "Failed to sync Python dependencies" }

    if (-not $SkipBackend) {
        & uv run pyinstaller --noconfirm --clean --distpath $resourcesDir --workpath $workDir $specFile
        if ($LASTEXITCODE -ne 0) { throw "Failed to build the Python sidecar" }
    }

    New-Item -ItemType Directory -Force -Path $modelCacheDir | Out-Null
    & uv run python -c "from fastembed import TextEmbedding; model = TextEmbedding(model_name='BAAI/bge-small-zh-v1.5', cache_dir=r'$modelCacheDir', threads=2, cuda=False); next(model.embed(['model validation']))"
    if ($LASTEXITCODE -ne 0) { throw "Failed to download the offline semantic model" }
    $modelFile = Get-ChildItem -LiteralPath $modelCacheDir -Filter "model_optimized.onnx" -Recurse -File | Select-Object -First 1
    if (-not $modelFile) {
        throw "The offline semantic model file is missing"
    }

    if (-not $SkipBrowser) {
        New-Item -ItemType Directory -Force -Path $browserDir | Out-Null
        $previousBrowserPath = $env:PLAYWRIGHT_BROWSERS_PATH
        $env:PLAYWRIGHT_BROWSERS_PATH = $browserDir
        try {
            & uv run playwright install --no-shell chromium
            if ($LASTEXITCODE -ne 0) { throw "Failed to install Chromium" }
        }
        finally {
            $env:PLAYWRIGHT_BROWSERS_PATH = $previousBrowserPath
        }
    }
}
finally {
    Pop-Location
}

$nodeExe = Join-Path $nodeDir "node.exe"
if (-not $SkipNode) {
    if (-not (Test-Path -LiteralPath $nodeExe)) {
        $archiveName = "node-$NodeVersion-win-x64.zip"
        $tempDir = Join-Path ([System.IO.Path]::GetTempPath()) "longhuguzhai-node-$NodeVersion"
        $archivePath = Join-Path $tempDir $archiveName
        $checksumsPath = Join-Path $tempDir "SHASUMS256.txt"
        $extractDir = Join-Path $tempDir "extract"

        if (Test-Path -LiteralPath $tempDir) {
            Remove-Item -LiteralPath $tempDir -Recurse -Force
        }
        New-Item -ItemType Directory -Force -Path $tempDir | Out-Null
        New-Item -ItemType Directory -Force -Path $extractDir | Out-Null

        Invoke-WebRequest -Uri "https://nodejs.org/dist/$NodeVersion/$archiveName" -OutFile $archivePath
        Invoke-WebRequest -Uri "https://nodejs.org/dist/$NodeVersion/SHASUMS256.txt" -OutFile $checksumsPath

        $checksumLine = Get-Content -LiteralPath $checksumsPath | Where-Object { $_ -match "\s$([regex]::Escape($archiveName))$" }
        if (-not $checksumLine) { throw "Node.js archive checksum was not found" }
        $expectedHash = ($checksumLine -split "\s+")[0].ToUpperInvariant()
        $actualHash = Get-Sha256 $archivePath
        if ($actualHash -ne $expectedHash) { throw "Node.js archive checksum verification failed" }

        Expand-Archive -LiteralPath $archivePath -DestinationPath $extractDir
        $nodeSourceDir = Join-Path $extractDir "node-$NodeVersion-win-x64"
        New-Item -ItemType Directory -Force -Path $nodeDir | Out-Null
        Copy-Item -LiteralPath (Join-Path $nodeSourceDir "node.exe") -Destination $nodeExe
        Copy-Item -LiteralPath (Join-Path $nodeSourceDir "LICENSE") -Destination (Join-Path $nodeDir "LICENSE")
        Remove-Item -LiteralPath $tempDir -Recurse -Force
    }
}

$manifest = [ordered]@{
    node = if (Test-Path -LiteralPath $nodeExe) { $NodeVersion } else { "external" }
    playwright = (& (Join-Path $mediaDir ".venv\Scripts\python.exe") -c "import importlib.metadata as m; print(m.version('playwright'))")
    python = (& (Join-Path $mediaDir ".venv\Scripts\python.exe") --version 2>&1)
    semanticModel = "BAAI/bge-small-zh-v1.5"
}
$manifest | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $resourcesDir "runtime-manifest.json") -Encoding utf8

Write-Host "Private runtime generated at: $resourcesDir"
