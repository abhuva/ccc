[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Assets,
    [string]$Python,
    [string]$MonitorPython
)
$ErrorActionPreference = 'Stop'
if (!$Python) { $Python = Join-Path $Assets 'voice/runtime/python.exe' }
if (!$MonitorPython) { $MonitorPython = Join-Path $Assets 'monitor-runtime/Scripts/python.exe' }
$tests = Join-Path (Split-Path -Parent $PSScriptRoot) 'tests'
$modules = @(Get-ChildItem -LiteralPath $tests -Filter 'test_*.py' -File | Sort-Object Name)
if (!$modules.Count) { throw 'No offline modules found.' }
$failed = @()
foreach ($item in $modules) {
    $module = $item.BaseName.Substring(5)
    $native = $module -in 'workspace', 'workspace_ocr', 'supernote', 'codex'
    $count = if ($module -eq 'workspace') { 5 } elseif ($module -eq 'codex') { 3 } else { 1 }
    $runtime = if ($native) { $MonitorPython } else { $Python }
    for ($index = 1; $index -le $count; $index++) {
        $group = "$module $index/$count"
        Write-Host "Checking $group"
        try {
            & "$PSScriptRoot/test.ps1" -Assets $Assets -Python $runtime -Pattern $item.Name -Shard $index -ShardCount $count -RequireBrowser:$native -AllowAllSkipped:($module -eq 'local_models')
        } catch {
            $failed += $group
            Write-Warning $_
        }
    }
}
if ($failed.Count) { throw "Failed groups $($failed -join ', ')" }
