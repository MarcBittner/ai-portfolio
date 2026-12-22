$user = 'j.lindqvist'
$group = 'SG-DealTeam'

$onPrimary = @(Get-ADGroupMember -Identity $group -Server DC01) -contains $user
New-Finding 'Group change is saved on DC01' $onPrimary "$user in $group on DC01: $onPrimary" 'The membership change was never made.'

$onBranch = @(Get-ADGroupMember -Identity $group -Server DC02) -contains $user
New-Finding 'Group change has reached DC02, where the laptop signs in' $onBranch "$user in $group on DC02: $onBranch" `
    'The drive map follows group membership, and the domain controller this laptop uses has the old list.'

$failures = @(Get-ADReplicationFailure -Target DC02)
New-Finding 'Replication into DC02 is healthy' ($failures.Count -eq 0) `
    (($failures | ForEach-Object { "$($_.FailureCount) failures since $($_.FirstFailureTime): $($_.LastError)" }) -join '; ') `
    'Every directory change since then is missing on DC02, including disabled accounts.'

$skewed = @(Get-ADDomainController | Where-Object { [math]::Abs($_.ClockOffsetSeconds) -gt 300 })
New-Finding 'Domain controller clocks are within 5 minutes' ($skewed.Count -eq 0) `
    (($skewed | ForEach-Object { "$($_.Name) is $($_.ClockOffsetSeconds) seconds out" }) -join '; ') `
    'Kerberos rejects more than 5 minutes of skew. Fix the clock first or replication will keep failing.'
