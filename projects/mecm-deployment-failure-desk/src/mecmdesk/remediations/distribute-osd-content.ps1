[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'

Import-Module "$($env:SMS_ADMIN_UI_PATH)\..\ConfigurationManager.psd1"
Set-Location '@SITE@:'
if ($PSCmdlet.ShouldProcess('@PACKAGE@', 'Distribute to @DP@')) {
    Start-CMContentDistribution -DriverPackageId '@PACKAGE@' -DistributionPointName '@DP@'
}
