[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Root,
    [Parameter(Mandatory)][string]$Assets,
    [Parameter(Mandatory)][uri]$Origin,
    [Parameter(Mandatory)][ipaddress]$IceAddress,
    [Parameter(Mandatory)][string]$LogDirectory
)

$ErrorActionPreference = 'Stop'
if (!$Origin.IsAbsoluteUri -or $Origin.Scheme -ne 'https' -or
    $Origin.AbsolutePath -ne '/' -or $Origin.UserInfo -or $Origin.Query -or $Origin.Fragment) {
    throw 'Supply the private HTTPS phone origin.'
}
$rootPath = (Resolve-Path -LiteralPath $Root).Path
$assetsPath = (Resolve-Path -LiteralPath $Assets).Path
$logs = (Resolve-Path -LiteralPath $LogDirectory).Path
$script = Join-Path $rootPath 'scripts/start.ps1'
$stdout = Join-Path $logs 'host.log'
$stderr = Join-Path $logs 'host.stderr.log'
$runs = Join-Path $logs 'host-runs.log'
$engine = Join-Path $env:SystemRoot 'System32/WindowsPowerShell/v1.0/powershell.exe'
$arguments = '-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "{0}" -Root "{1}" -Assets "{2}" -Headless -Phone -PhoneOrigin "{3}" -PhoneIceAddress "{4}"' -f
    $script, $rootPath, $assetsPath, $Origin.GetLeftPart([UriPartial]::Authority), $IceAddress

for ($attempt = 1; $attempt -le 3; $attempt++) {
    foreach ($log in @($stdout, $stderr)) {
        if (Test-Path -LiteralPath $log -PathType Leaf) {
            Copy-Item -LiteralPath $log -Destination "$log.previous" -Force
        }
    }

    # Redirect the process streams so native warnings stay out of PowerShell's error stream.
    $child = Start-Process -FilePath $engine -ArgumentList $arguments -WorkingDirectory $rootPath -WindowStyle Hidden `
        -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
    try {
        $null = $child.Handle
        Add-Content -LiteralPath $runs -Value "$(Get-Date -Format o) Started host launcher PID $($child.Id)"
        $child.WaitForExit()
        $code = $child.ExitCode
        Add-Content -LiteralPath $runs -Value "$(Get-Date -Format o) Host launcher exited with code $code"
    } finally {
        $child.Dispose()
    }
    if ($code -eq 0) { exit 0 }
    if ($attempt -lt 3) { Start-Sleep -Seconds 3 }
}
exit $code
