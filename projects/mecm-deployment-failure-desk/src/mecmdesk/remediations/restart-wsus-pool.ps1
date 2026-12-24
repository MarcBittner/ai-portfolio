[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'

Invoke-Command -ComputerName '@SUP@' -ScriptBlock {
    Import-Module WebAdministration
    # The default private memory limit is a common reason this pool stops; 0 removes the limit.
    Set-ItemProperty IIS:\AppPools\WsusPool -Name recycling.periodicRestart.privateMemory -Value 0
    Start-WebAppPool -Name WsusPool
    Get-WebAppPoolState -Name WsusPool
}
