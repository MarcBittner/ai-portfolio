$user = 'd.marsh@quillharbor.example'

$blocked = @(Get-MgAuditLogSignIn -UserPrincipalName $user | Where-Object { $_.ErrorCode -eq 53000 })
$device = Get-MgDeviceManagementManagedDevice | Where-Object { $_.User -eq $user }
New-Finding 'User can sign in from the phone' ($device.ComplianceState -eq 'compliant') `
    "$($blocked.Count) sign-ins refused with error 53000 (device not compliant); $($device.Model) iOS $($device.OsVersion) is $($device.ComplianceState)" `
    'The password is fine. Conditional Access is refusing the device.'

$policy = Get-MgDeviceManagementDeviceCompliancePolicy
$newest = Get-MgDeviceManagementManagedDevice | ForEach-Object { [version]$_.OsVersion } | Sort-Object -Descending | Select-Object -First 1
New-Finding 'Minimum iOS version is one that devices can reach' ([version]$policy.OsMinimumVersion -le $newest) `
    "policy '$($policy.DisplayName)' requires $($policy.OsMinimumVersion); newest iOS in the fleet is $newest" `
    'The policy asks for a version nobody has. It was probably typed as 18.10 instead of 18.1.'

$failing = @(Get-MgDeviceManagementManagedDevice | Where-Object { $_.ComplianceState -ne 'compliant' })
$total = @(Get-MgDeviceManagementManagedDevice).Count
New-Finding 'No other users are blocked the same way' ($failing.Count -eq 0) "$($failing.Count) of $total enrolled phones are noncompliant" `
    'This is a client-wide fault, not one user. Tell the client technology manager before more tickets arrive.'
