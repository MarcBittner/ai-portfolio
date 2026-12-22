$scope = '10.20.4.0'

$stats = Get-DhcpServerv4ScopeStatistics -ScopeId $scope
New-Finding 'Scope has free addresses' ($stats.Free -gt 5) "$($stats.InUse) of $($stats.Size) addresses leased, $($stats.Free) free" `
    'Laptops that come back after lunch cannot get an address. Restarting them does not create one.'

$lease = (Get-DhcpServerv4Scope -ScopeId $scope).LeaseDurationHours
New-Finding 'Lease time suits a floor with visitors' ($lease -le 24) "lease duration: $lease hours" `
    'A visitor who left on Monday still holds an address the following week.'

$stale = @(Get-DhcpServerv4Lease -ScopeId $scope | Where-Object { $_.HostName -like 'guest-*' -and $_.IdleHours -gt 8 })
New-Finding 'No addresses held by devices that have gone' ($stale.Count -eq 0) "$($stale.Count) guest devices idle for more than 8 hours" `
    'Guest devices are filling the staff scope. Plan a separate guest VLAN as project work.'
