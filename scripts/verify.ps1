# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

# Runs the full verification gate: check, lint, test and build, all at once, and then
# compares the node count of `bloodchess bench` with bench.txt. It also runs
# scripts/check_repo.blood, which keeps new code in Blood and under the license.
# Usage: powershell -ExecutionPolicy Bypass -File scripts/verify.ps1 [-Slow]
# Tests tagged `slow` run only with -Slow, which optimizes the tests: deep perft needs it.
# If a step fails, the logs are kept, and the last line says where.
#
# Clang does not always find the MSVC libraries by itself (the link step then
# fails with "could not open 'msvcrt.lib'"). When VCToolsInstallDir is unset,
# this script finds them with vswhere and sets it for this process only.

param([switch]$Slow)

$ErrorActionPreference = 'Stop'
$bloodVersion = '0.0.28'
$root = Split-Path -Parent $PSScriptRoot

function Find-VCTools {
    $vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path $vswhere)) { return $null }
    $installs = & $vswhere -products '*' -sort -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
    foreach ($install in $installs) {
        $versionFile = Join-Path $install 'VC\Auxiliary\Build\Microsoft.VCToolsVersion.default.txt'
        if (-not (Test-Path $versionFile)) { continue }
        $version = (Get-Content $versionFile -TotalCount 1).Trim()
        $tools = Join-Path $install "VC\Tools\MSVC\$version"
        if (Test-Path (Join-Path $tools 'lib\x64\msvcrt.lib')) { return "$tools\" }
    }
    return $null
}

if (-not $env:VCToolsInstallDir) {
    $tools = Find-VCTools
    if ($tools) {
        $env:VCToolsInstallDir = $tools
    } else {
        Write-Warning 'No MSVC C++ libraries found. Install the Visual Studio "Desktop development with C++" workload.'
    }
}

$found = & blood --version
Write-Host $found
if ($found -notlike "blood $bloodVersion *") {
    Write-Host "FAILED: this project is pinned to Blood $bloodVersion"
    exit 1
}
Write-Host "VCToolsInstallDir = $env:VCToolsInstallDir"

$testArgs = if ($Slow) { 'test --release' } else { 'test --skip-tag slow' }
$steps = @(
    @{ Name = 'check'; Args = 'check' }
    @{ Name = 'lint';  Args = 'lint' }
    @{ Name = 'test';  Args = $testArgs }
    @{ Name = 'build'; Args = 'build main --opt 3 --lto full -o bloodchess.exe' }
)

$logs = Join-Path ([IO.Path]::GetTempPath()) "bloodchess-verify-$(Get-Date -Format yyyyMMdd-HHmmss)-$PID"
New-Item -ItemType Directory -Path $logs | Out-Null
$failed = @()
$passed = $false
try {
    foreach ($step in $steps) {
        $step.Out = Join-Path $logs "$($step.Name).out"
        $step.Err = Join-Path $logs "$($step.Name).err"
        $step.Process = Start-Process blood -ArgumentList $step.Args -WorkingDirectory $root -NoNewWindow -PassThru `
            -RedirectStandardOutput $step.Out -RedirectStandardError $step.Err
        # Windows PowerShell only reports ExitCode if the handle was read while the process was open.
        $null = $step.Process.Handle
    }
    foreach ($step in $steps) {
        $step.Process.WaitForExit()
        $code = $step.Process.ExitCode
        Write-Host "`n== blood $($step.Args) (exit $code)"
        Get-Content $step.Out, $step.Err | Write-Host
        if ($code -ne 0) { $failed += $step.Name }
    }
    Push-Location $root
    try {
        # New files count before they are added, so that the gate finds what CI would.
        $files = & git ls-files --cached --others --exclude-standard
        $files | & blood run scripts/check_repo.blood
        $code = $LASTEXITCODE
    } finally { Pop-Location }
    Write-Host "`n== scripts/check_repo.blood (exit $code)"
    if ($code -ne 0) { $failed += 'check_repo' }
    if ($failed -notcontains 'build') {
        $want = (Get-Content (Join-Path $root 'bench.txt') -TotalCount 1).Trim()
        $report = & (Join-Path $root 'bloodchess.exe') bench
        $got = "$($report | Select-Object -First 1)" -replace '^Nodes searched\s*:\s*', ''
        Write-Host "`n== bloodchess bench: $got nodes, bench.txt says $want"
        if ($got -ne $want) {
            Write-Host 'The search or evaluation behaves differently. If that is intended, put the new number in bench.txt.'
            $failed += 'bench'
        }
    }
    $passed = -not $failed
} finally {
    if ($passed) { Remove-Item -Recurse -Force $logs }
}

if ($failed) {
    Write-Host "`nFAILED: $($failed -join ', '). Logs kept in $logs"
    exit 1
}
Write-Host "`nAll checks passed."
