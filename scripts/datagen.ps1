# Copyright (C) 2026 Faltiy
# SPDX-License-Identifier: GPL-3.0-only

# Makes training data with several copies of `bloodchess datagen`, each with its own seed and file.
# Usage: powershell -ExecutionPolicy Bypass -File scripts/datagen.ps1 FOLDER -GamesPerFile N
#            [-Seed N] [-Processes N] [-Nodes N] [-Engine PATH] [-Net PATH] [-Commit SHA]
#            [-NoteSeconds N]
#
# File `seed-7.vf` holds the games of seed 7. Stop with Ctrl+C at any time and give the same
# command to go on: each engine cuts an unfinished game off its file and plays the next one.
#
# The engine is copied into the folder the first time, and later runs use that copy, because a
# rebuilt engine may play differently and cannot continue old files. Use a new folder for it.
# The net is copied too, as `datagen.net`. A folder with that file always plays with it, also if
# -Net is left out. Another net needs a new folder.

param(
    [Parameter(Mandatory, Position = 0)][string]$Folder,
    [Parameter(Mandatory)][ValidateRange(1, [int]::MaxValue)][int]$GamesPerFile,
    # The first process uses this seed, the next one the seed after it, and so on.
    [ValidateRange(0, [int]::MaxValue)][int]$Seed = 1,
    [ValidateRange(1, 64)][int]$Processes = 5,
    [ValidateRange(100, [int]::MaxValue)][int]$Nodes = 5000,
    # The one in the repository root if not given.
    [string]$Engine,
    # A net file made by `pack-net`. The classical evaluation plays if not given.
    [string]$Net,
    # The full commit that the engine was built from, for the manifests. Later runs remember it.
    [ValidatePattern('^[0-9a-fA-F]{40}$')][string]$Commit,
    [ValidateRange(1, 3600)][int]$NoteSeconds = 30
)

$ErrorActionPreference = 'Stop'
# Not a default above: Windows PowerShell has no $PSScriptRoot there.
if (-not $Engine) { $Engine = Join-Path (Split-Path -Parent $PSScriptRoot) 'bloodchess.exe' }

# The engine reports every 100 games. `$null` until the first report.
function Read-Progress($log) {
    $pattern = '^(\d+) of \d+ games, (\d+) new positions, (\d+) per second'
    $last = Get-Content $log -Tail 5 | Select-String $pattern | Select-Object -Last 1
    if (-not $last) { return $null }
    $g = $last.Matches[0].Groups
    [pscustomobject]@{ Games = [long]$g[1].Value; Positions = [long]$g[2].Value; Rate = [long]$g[3].Value }
}

function Write-Progress-Note($jobs, $seconds) {
    $games = 0; $positions = 0; $rate = 0; $bytes = 0
    foreach ($job in $jobs) {
        $p = Read-Progress $job.Log
        if ($p) {
            $games += $p.Games
            $positions += $p.Positions
            if (-not $job.Process.HasExited) { $rate += $p.Rate }
        }
        if (Test-Path -LiteralPath $job.File) { $bytes += (Get-Item -LiteralPath $job.File).Length }
    }
    $speed = if ($rate) { ", $rate per second" } else { '' }
    Write-Host ('{0,6:n0} s: {1} of {2} games, {3} new positions{4}, {5:n1} MB' -f `
        $seconds, $games, ($GamesPerFile * $jobs.Count), $positions, $speed, ($bytes / 1MB))
}

if ($Folder -match '[\[\]]') {
    Write-Host 'FAILED: Start-Process cannot work in a folder with [ or ] in its name'
    exit 1
}
# An empty name, such as a variable that was never set, must not mean the classical evaluation.
if ($PSBoundParameters.ContainsKey('Net') -and -not ($Net -and (Test-Path -LiteralPath $Net -PathType Leaf))) {
    Write-Host "FAILED: there is no net file '$Net'"
    exit 1
}
New-Item -ItemType Directory -Force -Path $Folder | Out-Null
$Folder = (Resolve-Path -LiteralPath $Folder).ProviderPath
$copy = Join-Path $Folder 'bloodchess.exe'
if (-not (Test-Path -LiteralPath $copy)) {
    if (Get-ChildItem -LiteralPath $Folder -Filter 'seed-*.vf') {
        Write-Host "FAILED: $Folder has games but not the engine that played them (bloodchess.exe)"
        exit 1
    }
    Copy-Item -LiteralPath $Engine -Destination $copy
}
$netCopy = Join-Path $Folder 'datagen.net'
if ($Net) {
    $same = (Test-Path -LiteralPath $netCopy) -and
        (Get-FileHash -LiteralPath $Net).Hash -eq (Get-FileHash -LiteralPath $netCopy).Hash
    if (-not $same) {
        # A file without games may be left from a run that was stopped at once.
        if (Get-ChildItem -LiteralPath $Folder -Filter 'seed-*.vf' | Where-Object Length -gt 0) {
            Write-Host "FAILED: the games in $Folder were not made with this net. Use a new folder for it."
            exit 1
        }
        Copy-Item -LiteralPath $Net -Destination $netCopy
    }
}
$netOption = ''
$judge = 'the classical evaluation'
if (Test-Path -LiteralPath $netCopy) {
    $netOption = ' --net datagen.net'
    $judge = "the net datagen.net, SHA-256 $((Get-FileHash -LiteralPath $netCopy).Hash.ToLower())"
}

$commitOption = if ($Commit) { " --commit $($Commit.ToLower())" } else { '' }

$jobs = @()
for ($i = 0; $i -lt $Processes; $i++) {
    $name = "seed-$($Seed + $i)"
    $jobs += [pscustomobject]@{
        Name = $name; Process = $null
        File = Join-Path $Folder "$name.vf"
        Log = Join-Path $Folder "$name.log"
    }
}

# An engine keeps its log open for as long as it runs. If the last run was killed in a way that
# left engines behind, a second one on the same file would mix up the games.
foreach ($job in $jobs) {
    try { [IO.File]::Open($job.Log, 'OpenOrCreate', 'ReadWrite', 'None').Dispose() }
    catch [IO.IOException] {
        Write-Host "FAILED: another process is still writing $($job.Name). Wait for it, or end its bloodchess.exe in Task Manager."
        exit 1
    }
}

$clock = [Diagnostics.Stopwatch]::StartNew()
try {
    foreach ($job in $jobs) {
        # Relative names: Start-Process does not quote arguments, and the folder may have spaces.
        $job.Process = Start-Process $copy -WorkingDirectory $Folder -NoNewWindow -PassThru `
            -ArgumentList "datagen $($job.Name).vf --seed $($job.Name.Substring(5)) --games $GamesPerFile --nodes $Nodes$netOption$commitOption" `
            -RedirectStandardError $job.Log
        # Windows PowerShell only reports ExitCode if the handle was read while the process was open.
        $null = $job.Process.Handle
        # Keeps the PC usable. An engine that is already done has no priority to set.
        try { $job.Process.PriorityClass = 'BelowNormal' } catch { if (-not $job.Process.HasExited) { throw } }
    }
    Write-Host "$Processes processes, $GamesPerFile games each, $Nodes nodes per move, in $Folder"
    Write-Host "Playing with $judge"
    $next = $NoteSeconds
    while ($jobs | Where-Object { -not $_.Process.HasExited }) {
        Start-Sleep -Milliseconds 500
        if ($clock.Elapsed.TotalSeconds -ge $next) {
            Write-Progress-Note $jobs $clock.Elapsed.TotalSeconds
            $next += $NoteSeconds
        }
    }
} finally {
    # Also runs after Ctrl+C.
    foreach ($job in $jobs) {
        if ($job.Process -and -not $job.Process.HasExited) {
            try { $job.Process.Kill() } catch { if (-not $job.Process.HasExited) { throw } }
        }
    }
}

Write-Progress-Note $jobs $clock.Elapsed.TotalSeconds
$failed = @($jobs | Where-Object { $_.Process.ExitCode -ne 0 })
foreach ($job in $failed) {
    Write-Host "`n$($job.Name) failed with exit code $($job.Process.ExitCode):"
    Get-Content $job.Log -Tail 5 | Write-Host
}
if ($failed) {
    Write-Host "`nFAILED: $(($failed | ForEach-Object Name) -join ', ')"
    exit 1
}
Write-Host 'All files are complete. Check each one with `bloodchess.exe check-data` before use.'
# The engines say this too, but only in their logs. An engine from before the manifests writes none.
$unnamed = $jobs | Where-Object { (Get-Content -Raw -LiteralPath "$($_.File).manifest.json" -ErrorAction SilentlyContinue) -match '"engine_commit":\s*null' }
if ($unnamed) { Write-Host 'The manifests do not name the commit of the engine. Give the same command with -Commit to add it.' }
