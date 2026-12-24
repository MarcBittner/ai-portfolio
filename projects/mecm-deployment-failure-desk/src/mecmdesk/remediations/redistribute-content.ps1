[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'

Invoke-Command -ComputerName '@DP@' -ScriptBlock {
    Get-PSDrive -PSProvider FileSystem | Select-Object Name, @{ n = 'FreeGB'; e = { [math]::Round($_.Free / 1GB, 1) } }
}
# Free space on the content drive before going on.
$dp = Get-CimInstance -ComputerName $env:CM_SITE_SERVER -Namespace 'root\sms\site_@SITE@' -ClassName SMS_DistributionPoint -Filter "PackageID='@PACKAGE@' AND ServerNALPath LIKE '%@DP@%'"
if ($PSCmdlet.ShouldProcess('@PACKAGE@ on @DP@', 'Redistribute')) {
    Set-CimInstance -InputObject $dp -Property @{ RefreshNow = $true }
}
