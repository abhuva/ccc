[CmdletBinding()]
param(
    [string]$Assets,
    [string]$Pattern = 'test_*.py',
    [switch]$LocalModels,
    [ValidateRange(1,60)][int]$TimeoutSeconds = 60,
    [ValidateRange(1,100)][int]$ShardCount = 1,
    [ValidateRange(1,100)][int]$Shard = 1,
    [switch]$RequireBrowser,
    [switch]$AllowAllSkipped,
    [string]$Python
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if (!$Assets) {
    $Assets = Join-Path $root 'var'
    if (!$Python -and !(Test-Path -LiteralPath (Join-Path $Assets 'voice/runtime/python.exe'))) {
        $Assets = Join-Path (Split-Path -Parent $root) 'kindroid/var'
    }
}
$Assets = (Resolve-Path -LiteralPath $Assets).Path
if ($Python) {
    $Python = (Resolve-Path -LiteralPath $Python).Path
} else {
    $Python = Join-Path $Assets 'voice/runtime/python.exe'
}
if (!(Test-Path -LiteralPath $Python -PathType Leaf)) { throw 'Test Python interpreter is missing.' }
$logs = Join-Path ([IO.Path]::GetTempPath()) ('voice-harness-tests-' + [guid]::NewGuid())
New-Item -ItemType Directory -Path $logs | Out-Null
$stdout = Join-Path $logs 'stdout.txt'
$stderr = Join-Path $logs 'stderr.txt'
if ($Shard -gt $ShardCount) { throw 'Shard exceeds ShardCount.' }
$arguments = @('scripts/run_tests.py', ('"{0}"' -f $Pattern), ('"{0}"' -f $Assets), [string][bool]$LocalModels,
               $Shard, $ShardCount, [string][bool]$RequireBrowser, [string][bool]$AllowAllSkipped)
$p = Start-Process -FilePath $Python -ArgumentList $arguments -WorkingDirectory $root -PassThru `
    -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$handle = $p.Handle
$completed = $p.WaitForExit(1000 * $TimeoutSeconds)
if (!$completed) {
    Stop-Process -Id $p.Id -Force
    $null = $p.WaitForExit(5000)
}
Get-Content -LiteralPath $stdout
Get-Content -LiteralPath $stderr
Write-Host "Test logs in $logs"
if (!$completed) { throw "Test process exceeded $TimeoutSeconds seconds." }
if ($p.ExitCode -ne 0) { throw "Test process failed with exit code $($p.ExitCode)." }
