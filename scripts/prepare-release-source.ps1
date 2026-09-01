param(
    [string]$Destination = (Join-Path (Resolve-Path (Join-Path $PSScriptRoot "..\..")) "longhu-review-insight")
)

$ErrorActionPreference = "Stop"
$appDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$workspaceDir = (Resolve-Path (Join-Path $appDir "..")).Path
$mediaDir = Join-Path $workspaceDir "mediacrawler"
$destinationPath = [System.IO.Path]::GetFullPath($Destination)

if (Test-Path -LiteralPath $destinationPath) {
    throw "Release source destination already exists: $destinationPath"
}

New-Item -ItemType Directory -Path $destinationPath | Out-Null

$appItems = @(
    "index.html",
    "LICENSE",
    "package.json",
    "pnpm-lock.yaml",
    "tailwind.config.js",
    "tsconfig.json",
    "vite.config.ts",
    "src",
    "src-tauri\build.rs",
    "src-tauri\Cargo.lock",
    "src-tauri\Cargo.toml",
    "src-tauri\icons",
    "src-tauri\src",
    "src-tauri\tauri.conf.json",
    "python-sidecar\crawler_sidecar.py",
    "python-sidecar\crawler-backend.spec",
    "scripts\build-installer.ps1",
    "scripts\build-sidecar.ps1",
    "scripts\prepare-release-source.ps1"
)

foreach ($relativePath in $appItems) {
    $sourcePath = Join-Path $appDir $relativePath
    $targetPath = Join-Path $destinationPath $relativePath
    $targetParent = Split-Path -Parent $targetPath
    New-Item -ItemType Directory -Force -Path $targetParent | Out-Null
    Copy-Item -LiteralPath $sourcePath -Destination $targetPath -Recurse
}

$mediaTarget = Join-Path $destinationPath "mediacrawler"
New-Item -ItemType Directory -Path $mediaTarget | Out-Null
$mediaItems = @(
    ".python-version",
    "LICENSE",
    "analyze_comments.py",
    "main.py",
    "pyproject.toml",
    "requirements.txt",
    "uv.lock",
    "var.py",
    "base",
    "cache",
    "cmd_arg",
    "config",
    "constant",
    "database",
    "libs",
    "media_platform",
    "model",
    "proxy",
    "store",
    "tools",
    "tests\test_analyze_comments.py",
    "docs\STZHONGS.TTF",
    "docs\hit_stopwords.txt"
)

foreach ($relativePath in $mediaItems) {
    $sourcePath = Join-Path $mediaDir $relativePath
    $targetPath = Join-Path $mediaTarget $relativePath
    $targetParent = Split-Path -Parent $targetPath
    New-Item -ItemType Directory -Force -Path $targetParent | Out-Null
    Copy-Item -LiteralPath $sourcePath -Destination $targetPath -Recurse
}

Write-Host "Release source prepared at: $destinationPath"
