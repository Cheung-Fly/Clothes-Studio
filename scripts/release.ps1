#Requires -Version 5.1
<#
.SYNOPSIS
  创建发布 tag：校验版本号、发布说明、CHANGELOG 与工作区状态，然后打 annotated tag。

.NOTES
  刻意不捕获任何原生命令的输出（只在沙箱/CI 中通过退出码判断），避免管道限制。

.EXAMPLE
  ./scripts/release.ps1 -Version v0.2.0
#>
param(
    [Parameter(Mandatory = $true)]
    [string]$Version
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if ($Version -notmatch '^v\d+\.\d+\.\d+(-rc\.\d+)?$') {
    throw "版本号必须形如 v0.2.0 或 v0.2.0-rc.1，当前: $Version"
}

$plain = $Version.TrimStart('v')

git rev-parse --verify --quiet "refs/tags/$Version"
if ($LASTEXITCODE -eq 0) {
    throw "tag $Version 已存在"
}

$notes = "docs/releases/$Version.md"
if (-not (Test-Path $notes)) {
    throw "缺少发布说明: $notes（参考 docs/releases/TEMPLATE.md）"
}

$pyproject = Get-Content "services/api/pyproject.toml" -Raw
if (-not $pyproject.Contains('version = "' + $plain + '"')) {
    throw "services/api/pyproject.toml 的 version 与 tag 不一致（应为 $plain）"
}

$changelog = Get-Content "CHANGELOG.md" -Raw
if (-not $changelog.Contains("## [$plain]")) {
    throw "CHANGELOG.md 缺少 ## [$plain] 段落"
}

git diff --quiet
if ($LASTEXITCODE -ne 0) {
    throw "工作区存在未提交的修改，请先提交"
}

git diff --cached --quiet
if ($LASTEXITCODE -ne 0) {
    throw "存在已暂存但未提交的变更，请先提交"
}

git tag -a $Version -m "release: $Version"
if ($LASTEXITCODE -ne 0) {
    throw "创建 tag 失败"
}

Write-Host "✔ 已创建 annotated tag $Version"
Write-Host ""
Write-Host "下一步："
Write-Host "  git push origin main"
Write-Host "  git push origin $Version"
Write-Host ""
Write-Host "推送 tag 后，GitHub Actions 会自动校验版本并创建 Release。"
