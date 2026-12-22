$user = 'r.okafor@larkspur.example'

Remove-InboxRule -Mailbox $user -Identity '..'
Update-MgIdentityConditionalAccessPolicy -DisplayName 'Block legacy authentication' -State enabled
Revoke-MgUserSignInSession -UserId $user
Set-HostedContentFilterPolicy -Identity Default -AllowedSenderDomains @{ Remove = 'fundadmin.example' }
