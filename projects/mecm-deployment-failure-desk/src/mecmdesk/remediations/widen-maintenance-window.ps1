[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'

Import-Module "$($env:SMS_ADMIN_UI_PATH)\..\ConfigurationManager.psd1"
Set-Location '@SITE@:'
$collection = Get-CMDeviceCollection -Name '@COLLECTION@'
$window = Get-CMMaintenanceWindow -CollectionId $collection.CollectionID | Select-Object -First 1
$schedule = New-CMSchedule -Start (Get-Date '02:00') -DurationInterval Minutes -DurationCount @MINUTES@ -RecurInterval Days -RecurCount 1
if ($PSCmdlet.ShouldProcess('@COLLECTION@', "Set maintenance window to @MINUTES@ minutes")) {
    Set-CMMaintenanceWindow -CollectionId $collection.CollectionID -Name $window.Name -Schedule $schedule
}
