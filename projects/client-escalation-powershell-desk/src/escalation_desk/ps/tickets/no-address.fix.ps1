$scope = '10.20.4.0'

Get-DhcpServerv4Lease -ScopeId $scope | Where-Object { $_.HostName -like 'guest-*' -and $_.IdleHours -gt 8 } | Remove-DhcpServerv4Lease
Set-DhcpServerv4Scope -ScopeId $scope -LeaseDuration (New-TimeSpan -Hours 8)
