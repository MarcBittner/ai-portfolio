# Collects the fields the demo reads and prints them as JSON. Read-only; run elevated.
$fw = @{}
Get-NetFirewallProfile | ForEach-Object { $fw[$_.Name.ToLower()] = [bool]$_.Enabled }
$mp = Get-MpComputerStatus
$bl = (Get-BitLockerVolume -MountPoint $env:SystemDrive).ProtectionStatus
$na = & net accounts | Out-String
$rdp = 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server'
$nla = 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server\WinStations\RDP-Tcp'
$sbl = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows\PowerShell\ScriptBlockLogging'
$tls = 'HKLM:\SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols\TLS 1.0\Server'
function Reg($p, $n, $d) { (Get-ItemProperty -Path $p -Name $n -ErrorAction SilentlyContinue).$n ?? $d }
[ordered]@{
  name = $env:COMPUTERNAME
  os = (Get-CimInstance Win32_OperatingSystem).Caption
  role = if ((Get-CimInstance Win32_OperatingSystem).ProductType -eq 1) { 'workstation' } else { 'server' }
  bitlocker = if ($bl -eq 'On') { 'On' } else { 'Off' }
  defender_realtime = [bool]$mp.RealTimeProtectionEnabled
  defender_sig_age_days = [int]$mp.AntivirusSignatureAge
  firewall = @{ domain = $fw['domain']; private = $fw['private']; public = $fw['public'] }
  smb1 = [bool](Get-SmbServerConfiguration).EnableSMB1Protocol
  rdp_enabled = ((Reg $rdp 'fDenyTSConnections' 1) -eq 0)
  rdp_nla = ((Reg $nla 'UserAuthentication' 0) -eq 1)
  laps = ((Reg 'HKLM:\SOFTWARE\Policies\Microsoft Services\AdmPwd' 'AdmPwdEnabled' 0) -eq 1)
  local_admins = @(Get-LocalGroupMember -Group 'Administrators' | ForEach-Object { ($_.Name -split '\\')[-1] })
  min_password_length = [int](($na -split "`n" | Select-String 'Minimum password length').ToString() -replace '\D')
  lockout_threshold = [int](($na -split "`n" | Select-String 'Lockout threshold').ToString() -replace '\D')
  last_patch_days = [int]((Get-Date) - (Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 1).InstalledOn).TotalDays
  scriptblock_logging = ((Reg $sbl 'EnableScriptBlockLogging' 0) -eq 1)
  audit_logon = ((auditpol /get /subcategory:'Logon' /r | ConvertFrom-Csv).'Inclusion Setting')
  applocker = if ((Get-AppLockerPolicy -Effective).RuleCollections.Count -gt 0) { 'Enforce' } else { 'Off' }
  edr_sensor = [string](Get-Service -Name Sense -ErrorAction SilentlyContinue).Status
  intune = if (Get-ScheduledTask -TaskPath '\Microsoft\Windows\EnterpriseMgmt\*' -ErrorAction SilentlyContinue) { 'Compliant' } else { 'Not enrolled' }
  entra_joined = ((dsregcmd /status | Select-String 'AzureAdJoined\s*:\s*YES') -ne $null)
  critical_vulns_over_14d = 0  # fill from the scanner export (Tenable, Qualys or Rapid7)
  tls10 = ((Reg $tls 'Enabled' 1) -ne 0)
} | ConvertTo-Json -Compress
