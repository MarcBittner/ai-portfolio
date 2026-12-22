# Recycles an IIS application pool only when its health check fails, and logs the run so the saved time can be counted.
[CmdletBinding(SupportsShouldProcess)]
param(
    [Parameter(Mandatory)] [string] $AppPool,
    [Parameter(Mandatory)] [uri] $HealthUrl,
    [string] $LogPath = "$env:ProgramData\toil\app-pool.csv"
)
$ErrorActionPreference = 'Stop'
Import-Module WebAdministration

function Test-Healthy {
    try { (Invoke-WebRequest -Uri $HealthUrl -UseBasicParsing -TimeoutSec 10).StatusCode -eq 200 }
    catch { $false }
}

if (Test-Healthy) { return }
if ($PSCmdlet.ShouldProcess($AppPool, 'Recycle application pool')) {
    Restart-WebAppPool -Name $AppPool
    Start-Sleep -Seconds 15
    $healthy = Test-Healthy
    New-Item -ItemType Directory -Force -Path (Split-Path $LogPath) | Out-Null
    [pscustomobject]@{ Time = (Get-Date).ToString('o'); AppPool = $AppPool; Healthy = $healthy } | Export-Csv -Path $LogPath -Append -NoTypeInformation
    if (-not $healthy) { throw "$AppPool is still unhealthy after a recycle. Page on-call." }
}
