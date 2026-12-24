[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'

Invoke-Command -ComputerName @DEVICES@ -ScriptBlock {
    winmgmt /verifyrepository
    if ($LASTEXITCODE -ne 0) { winmgmt /salvagerepository }
    Restart-Service -Name ccmexec -Force
    Start-Sleep -Seconds 60
    # {..113} is the software updates scan cycle
    Invoke-CimMethod -Namespace root\ccm -ClassName SMS_Client -MethodName TriggerSchedule -Arguments @{ sScheduleID = '{00000000-0000-0000-0000-000000000113}' }
}
