<#
Reads who can open which mailbox, and who really did in the last 90 days. Changes nothing.
Writes mailboxes.csv, permissions.csv, members.csv and usage.csv for the planning page.
Connect to Exchange Online first. The audit search needs the View-Only Audit Logs role; without it use -SkipUsage.
#>
[CmdletBinding()]
param(
    [string]$OutDir = 'mailbox-rights',
    [int]$Days = 90,
    [switch]$SkipUsage
)
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

function Get-Bytes($Size) {
    if ("$Size" -match '\(([\d,. ]+) bytes\)') { return [double]($Matches[1] -replace '[,. ]', '') }
    return 0
}
function Save($Rows, [string]$Name, [string[]]$Columns) {
    $file = Join-Path $OutDir "$Name.csv"
    if (@($Rows).Count) { $Rows | Select-Object $Columns | Export-Csv -Path $file -NoTypeInformation -Encoding UTF8 }
    else { Set-Content -Path $file -Value ($Columns -join ',') -Encoding UTF8 }
}

$recipients = @{}
function Resolve-Address([string]$Who) {
    if (-not $recipients.ContainsKey($Who)) {
        $found = @(Get-Recipient -Identity $Who -ErrorAction SilentlyContinue)
        # Two people with one display name cannot be told apart, so the raw text is kept and the page lists it.
        $recipients[$Who] = if ($found.Count -eq 1) { $found[0] } else { $null }
    }
    if ($recipients[$Who]) { "$($recipients[$Who].PrimarySmtpAddress)" } else { $Who }
}

$mailboxes = @(Get-Mailbox -ResultSize Unlimited -RecipientTypeDetails UserMailbox, SharedMailbox, RoomMailbox, EquipmentMailbox)
$boxes = [Collections.Generic.List[object]]::new()
$grants = [Collections.Generic.List[object]]::new()
$n = 0
foreach ($m in $mailboxes) {
    $address = "$($m.PrimarySmtpAddress)"
    Write-Progress -Activity 'Reading mailboxes' -Status $address -PercentComplete (100 * $n++ / $mailboxes.Count)
    $size = Get-Bytes (Get-MailboxStatistics -Identity $address -ErrorAction SilentlyContinue).TotalItemSize
    $largest = 0
    foreach ($f in Get-MailboxFolderStatistics -Identity $address -IncludeAnalysis -ErrorAction SilentlyContinue) {
        $largest = [Math]::Max($largest, (Get-Bytes $f.TopSubjectSize))
    }
    $boxes.Add([pscustomobject]@{
        Address = $address; DisplayName = $m.DisplayName; Type = "$($m.RecipientTypeDetails)"
        Department = (Get-User -Identity $address).Department
        SizeGB = [Math]::Round($size / 1GB, 1).ToString([cultureinfo]::InvariantCulture)
        LargestItemMB = [Math]::Round($largest / 1MB); Wave = ''
    })
    foreach ($p in Get-MailboxPermission -Identity $address) {
        if ("$($p.AccessRights)" -notmatch 'FullAccess') { continue }
        $grants.Add([pscustomobject]@{ Mailbox = $address; Trustee = Resolve-Address "$($p.User)"; AccessRights = 'FullAccess'; IsInherited = $p.IsInherited; Deny = $p.Deny })
    }
    foreach ($p in Get-RecipientPermission -Identity $address) {
        if ("$($p.AccessRights)" -notmatch 'SendAs') { continue }
        $grants.Add([pscustomobject]@{ Mailbox = $address; Trustee = Resolve-Address "$($p.Trustee)"; AccessRights = 'SendAs'; IsInherited = $p.IsInherited; Deny = "$($p.AccessControlType)" -eq 'Deny' })
    }
    foreach ($who in $m.GrantSendOnBehalfTo) {
        $grants.Add([pscustomobject]@{ Mailbox = $address; Trustee = Resolve-Address "$who"; AccessRights = 'SendOnBehalf'; IsInherited = $false; Deny = $false })
    }
    # The calendar folder is named in the mailbox language.
    $calendar = Get-MailboxFolderStatistics -Identity $address -FolderScope Calendar -ErrorAction SilentlyContinue | Where-Object FolderType -eq 'Calendar' | Select-Object -First 1
    if ($calendar) {
        foreach ($p in Get-MailboxFolderPermission -Identity "${address}:\$($calendar.Name)" -ErrorAction SilentlyContinue) {
            if ("$($p.User)" -in 'Default', 'Anonymous') { continue }
            $grants.Add([pscustomobject]@{ Mailbox = $address; Trustee = Resolve-Address "$($p.User)"; AccessRights = "Calendar:$(@($p.AccessRights)[0])"; IsInherited = $false; Deny = $false })
        }
    }
}

$members = [Collections.Generic.List[object]]::new()
$todo = [Collections.Generic.Queue[string]]::new()
$seen = @{}
foreach ($r in @($recipients.Values)) { if ($r -and "$($r.RecipientTypeDetails)" -match 'Group') { $todo.Enqueue("$($r.PrimarySmtpAddress)") } }
while ($todo.Count) {
    $group = $todo.Dequeue()
    if ($seen[$group]) { continue }
    $seen[$group] = $true
    foreach ($m in Get-DistributionGroupMember -Identity $group -ResultSize Unlimited -ErrorAction SilentlyContinue) {
        $members.Add([pscustomobject]@{ Group = $group; Member = "$($m.PrimarySmtpAddress)" })
        if ("$($m.RecipientTypeDetails)" -match 'Group') { $todo.Enqueue("$($m.PrimarySmtpAddress)") }
    }
}

Save $boxes 'mailboxes' @('Address', 'DisplayName', 'Type', 'Department', 'SizeGB', 'LargestItemMB', 'Wave')
Save $grants 'permissions' @('Mailbox', 'Trustee', 'AccessRights', 'IsInherited', 'Deny')
Save $members 'members' @('Group', 'Member')

if (-not $SkipUsage) {
    # Asked one day at a time, because one audit session returns at most 50,000 rows.
    $used = @{}
    $end = (Get-Date).ToUniversalTime().Date.AddDays(1)
    for ($d = $end.AddDays(-$Days); $d -lt $end; $d = $d.AddDays(1)) {
        $session = "rights-$($d.ToString('yyyyMMdd'))-$(Get-Random)"
        $count = 0
        do {
            $page = @(Search-UnifiedAuditLog -StartDate $d -EndDate $d.AddDays(1) -Operations MailItemsAccessed, SendAs, SendOnBehalf -SessionId $session -SessionCommand ReturnLargeSet -ResultSize 5000)
            $count += $page.Count
            foreach ($row in $page) {
                $a = $row.AuditData | ConvertFrom-Json
                # 2 is a delegate; owners and administrators are left out.
                if ($a.LogonType -ne 2 -or -not $a.MailboxOwnerUPN) { continue }
                $day = ([datetime]$a.CreationTime).ToString('yyyy-MM-dd')
                $used["$($a.MailboxOwnerUPN)|$($a.UserId)|$day".ToLowerInvariant()] = $true
            }
        } while ($page.Count)
        if ($count -ge 50000) { Write-Warning "$($d.ToString('yyyy-MM-dd')) hit the 50,000 row limit, so use on that day is counted too low." }
    }
    $usage = $used.Keys | Group-Object { ($_ -split '\|')[0..1] -join '|' } | ForEach-Object {
        $mailbox, $delegate = $_.Name -split '\|'
        [pscustomobject]@{ Mailbox = Resolve-Address $mailbox; Delegate = Resolve-Address $delegate; DaysUsed = $_.Count }
    }
    Save $usage 'usage' @('Mailbox', 'Delegate', 'DaysUsed')
}
Write-Output "Wrote $($boxes.Count) mailboxes and $($grants.Count) grants to $OutDir"
