$user = 'r.okafor@larkspur.example'
$domain = $user.Split('@')[1]

$forwarding = @(Get-InboxRule -Mailbox $user | Where-Object { $_.ForwardTo -and $_.ForwardTo -notlike "*@$domain" })
New-Finding 'Inbox rules that send mail outside the firm' ($forwarding.Count -eq 0) `
    (($forwarding | ForEach-Object { "rule '$($_.Name)' forwards '$($_.SubjectContainsWords)' to $($_.ForwardTo) and deletes the copy" }) -join '; ') `
    'The mail did arrive. A rule in the mailbox moved it out. Treat this as a compromised account, not a spam filter fault.'

$legacy = @(Get-MgAuditLogSignIn -UserPrincipalName $user | Where-Object { $_.Status -eq 'success' -and $_.ClientApp -eq 'IMAP' })
$revoked = $global:Tenant.sessionsRevoked -contains $user
New-Finding 'Sessions opened by password-only sign-ins are closed' ($legacy.Count -eq 0 -or $revoked) `
    (($legacy | ForEach-Object { "$($_.Time) IMAP sign-in from $($_.Location), no MFA" }) -join '; ') `
    'Someone else has a working session. A password change alone does not end it.'

$block = Get-MgIdentityConditionalAccessPolicy | Where-Object { $_.DisplayName -eq 'Block legacy authentication' }
New-Finding 'Legacy authentication is blocked' ($block.State -eq 'enabled') "policy state: $($block.State)" `
    'The block policy was left in report-only mode, so password-only protocols still get in.'

$allowed = @((Get-HostedContentFilterPolicy).AllowedSenderDomains)
New-Finding 'No allow-list entry that skips spam filtering' ($allowed.Count -eq 0) "allowed sender domains: $($allowed -join ', ')" `
    'The allow entry added during triage lets anyone spoofing that domain past the filter.'
