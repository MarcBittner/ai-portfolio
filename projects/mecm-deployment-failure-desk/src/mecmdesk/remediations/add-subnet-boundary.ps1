[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'

Import-Module "$($env:SMS_ADMIN_UI_PATH)\..\ConfigurationManager.psd1"
Set-Location '@SITE@:'
if ($PSCmdlet.ShouldProcess('@SUBNET@', 'Create boundary and add to @GROUP@')) {
    $boundary = New-CMBoundary -Name 'Cedar Imaging @SUBNET@' -Type IPSubnet -Value '@SUBNET@'
    Add-CMBoundaryToGroup -BoundaryId $boundary.BoundaryID -BoundaryGroupName '@GROUP@'
}
