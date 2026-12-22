# Stand-ins named after real Microsoft cmdlets. They read and change an invented client snapshot, never a tenant.

function New-Finding {
    param([string]$Check, [bool]$Ok, [string]$Evidence, [string]$Means)
    [ordered]@{ check = $Check; ok = $Ok; evidence = $Evidence; means = if ($Ok) { '' } else { $Means } }
}

function Get-InboxRule { param([string]$Mailbox) $global:Tenant.inboxRules | Where-Object { $_.Mailbox -eq $Mailbox } }
function Remove-InboxRule {
    param([string]$Mailbox, [string]$Identity)
    $global:Tenant.inboxRules = @($global:Tenant.inboxRules | Where-Object { -not ($_.Mailbox -eq $Mailbox -and $_.Name -eq $Identity) })
}
function Get-MgAuditLogSignIn { param([string]$UserPrincipalName) $global:Tenant.signIns | Where-Object { $_.UserPrincipalName -eq $UserPrincipalName } }
function Revoke-MgUserSignInSession { param([string]$UserId) $global:Tenant.sessionsRevoked = @($global:Tenant.sessionsRevoked) + $UserId }
function Get-MgIdentityConditionalAccessPolicy { $global:Tenant.conditionalAccess }
function Update-MgIdentityConditionalAccessPolicy {
    param([string]$DisplayName, [ValidateSet('enabled', 'disabled', 'enabledForReportingButNotEnforced')][string]$State)
    ($global:Tenant.conditionalAccess | Where-Object { $_.DisplayName -eq $DisplayName }).State = $State
}
function Get-HostedContentFilterPolicy { $global:Tenant.contentFilter }
function Set-HostedContentFilterPolicy {
    param([string]$Identity, [hashtable]$AllowedSenderDomains)
    $global:Tenant.contentFilter.AllowedSenderDomains = @($global:Tenant.contentFilter.AllowedSenderDomains | Where-Object { $_ -ne $AllowedSenderDomains.Remove })
}

function Get-MgDeviceManagementManagedDevice { $global:Tenant.devices }
function Get-MgDeviceManagementDeviceCompliancePolicy { $global:Tenant.compliancePolicy }
function Update-MgDeviceManagementDeviceCompliancePolicy {
    param([string]$DisplayName, [version]$OsMinimumVersion)
    $global:Tenant.compliancePolicy.OsMinimumVersion = "$OsMinimumVersion"
}
function Sync-MgDeviceManagementManagedDevice {
    $minimum = [version]$global:Tenant.compliancePolicy.OsMinimumVersion
    foreach ($device in $global:Tenant.devices) {
        $device.ComplianceState = if ([version]$device.OsVersion -ge $minimum -and $device.IsEncrypted) { 'compliant' } else { 'noncompliant' }
    }
}

function Get-ADGroupMember {
    param([string]$Identity, [string]$Server)
    $global:Tenant.domainControllers[$Server].groups[$Identity]
}
function Get-ADDomainController { $global:Tenant.domainControllers.Keys | Sort-Object | ForEach-Object { @{ Name = $_ } + $global:Tenant.domainControllers[$_] } }
function Get-ADReplicationFailure { param([string]$Target) $global:Tenant.replicationFailures | Where-Object { $_.Server -eq $Target } }
function Sync-DomainControllerClock { param([string]$ComputerName) $global:Tenant.domainControllers[$ComputerName].ClockOffsetSeconds = 0 }
function Sync-ADDomain {
    param([string]$Source, [string]$Destination)
    $from = $global:Tenant.domainControllers[$Source]
    $to = $global:Tenant.domainControllers[$Destination]
    if ([math]::Abs($to.ClockOffsetSeconds) -gt 300) { throw "Replication to $Destination failed: clock skew too great" }
    foreach ($group in @($from.groups.Keys)) { $to.groups[$group] = @($from.groups[$group]) }
    $global:Tenant.replicationFailures = @($global:Tenant.replicationFailures | Where-Object { $_.Server -ne $Destination })
}

function Get-DhcpServerv4Scope { param([string]$ScopeId) $global:Tenant.scopes | Where-Object { $_.ScopeId -eq $ScopeId } }
function Get-DhcpServerv4Lease { param([string]$ScopeId) $global:Tenant.leases | Where-Object { $_.ScopeId -eq $ScopeId } }
function Get-DhcpServerv4ScopeStatistics {
    param([string]$ScopeId)
    $scope = Get-DhcpServerv4Scope -ScopeId $ScopeId
    $size = [int]($scope.EndRange.Split('.')[-1]) - [int]($scope.StartRange.Split('.')[-1]) + 1
    $used = @(Get-DhcpServerv4Lease -ScopeId $ScopeId).Count
    @{ Size = $size; InUse = $used; Free = $size - $used }
}
function Set-DhcpServerv4Scope {
    param([string]$ScopeId, [timespan]$LeaseDuration, [string]$EndRange)
    $scope = Get-DhcpServerv4Scope -ScopeId $ScopeId
    if ($LeaseDuration) { $scope.LeaseDurationHours = $LeaseDuration.TotalHours }
    if ($EndRange) { $scope.EndRange = $EndRange }
}
function Remove-DhcpServerv4Lease {
    param([Parameter(ValueFromPipeline)]$Lease)
    process { $global:Tenant.leases = @($global:Tenant.leases | Where-Object { $_.IPAddress -ne $Lease.IPAddress }) }
}
