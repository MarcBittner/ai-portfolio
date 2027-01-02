<#
Collects the files the check reads, from one Active Directory domain. It reads only: nothing in
the domain is changed. Run it on a domain controller, once per client, with Microsoft's two
scripts (github.com/microsoft/Kerberos-Crypto, MIT) in the same folder:
    .\collect.ps1 -OutputFolder .\out
Dot-source it (. .\collect.ps1) to load the functions without collecting anything.
#>
param([string]$OutputFolder = '.\out')

function ConvertTo-DayText($Value) {
    if ($null -eq $Value) { return '' }
    if ($Value -is [datetime]) { return $Value.ToUniversalTime().ToString('yyyy-MM-dd') }
    if ([long]$Value -le 0) { return '' }
    [datetime]::FromFileTimeUtc([long]$Value).ToString('yyyy-MM-dd')
}

function ConvertTo-AccountRow($Object) {
    [pscustomobject]@{
        SamAccountName                  = $Object.sAMAccountName
        ObjectClass                     = $Object.ObjectClass
        operatingSystem                 = $Object.operatingSystem
        'msDS-SupportedEncryptionTypes' = $Object.'msDS-SupportedEncryptionTypes'
        pwdLastSet                      = ConvertTo-DayText $Object.pwdLastSet
        servicePrincipalName            = @($Object.servicePrincipalName)[0]
    }
}

function Save-Rows($Rows, [string]$Name) {
    $Rows | Export-Csv -Path (Join-Path $OutputFolder $Name) -NoTypeInformation
}

function Invoke-Collection {
    $ErrorActionPreference = 'Stop'
    Import-Module ActiveDirectory
    New-Item -ItemType Directory -Force -Path $OutputFolder | Out-Null

    $objects = Get-ADObject -LDAPFilter '(servicePrincipalName=*)' -Properties sAMAccountName,
        operatingSystem, msDS-SupportedEncryptionTypes, pwdLastSet, servicePrincipalName
    Save-Rows ($objects | ForEach-Object { ConvertTo-AccountRow $_ }) 'accounts.csv'

    $controllers = Get-ADDomainController -Filter *
    $rows = @($controllers | ForEach-Object {
            $facts = Invoke-Command -ComputerName $_.HostName -ScriptBlock {
                $kdc = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\services\KDC'
                [pscustomobject]@{
                    Value   = $kdc.DefaultDomainSupportedEncTypes
                    Updated = (Get-HotFix | Sort-Object InstalledOn | Select-Object -Last 1).InstalledOn
                    LogFrom = (Get-WinEvent -LogName Security -Oldest -MaxEvents 1).TimeCreated
                }
            }
            [pscustomobject]@{
                Name                           = $_.Name
                OperatingSystem                = $_.OperatingSystem
                LastUpdate                     = $facts.Updated.ToString('yyyy-MM')
                DefaultDomainSupportedEncTypes = if ($null -ne $facts.Value) {
                    '0x{0:X}' -f $facts.Value
                }
                LogFrom                        = ConvertTo-DayText $facts.LogFrom
            }
        })
    Save-Rows $rows 'domain_controllers.csv'
    $oldest = ($rows.LogFrom | Sort-Object | Select-Object -First 1)

    $domain = Get-ADDomain
    # This group appears when a domain can first make the newer keys.
    $since = (Get-ADGroup -Identity "$($domain.DomainSID)-521" -Properties whenCreated).whenCreated
    @{ name = $domain.Name; domain = $domain.DNSRoot; aes_since = ConvertTo-DayText $since
        log_days = [int]((Get-Date) - [datetime]$oldest).TotalDays } |
        ConvertTo-Json | Set-Content (Join-Path $OutputFolder 'domain.json')

    Save-Rows (& "$PSScriptRoot\Get-KerbEncryptionUsage.ps1" -SearchScope AllKdcs) 'usage.csv'
    Save-Rows (& "$PSScriptRoot\List-AccountKeys.ps1" -SearchScope AllKdcs) 'keys.csv'

    Save-Rows ($controllers | ForEach-Object {
            Get-WinEvent -ComputerName $_.HostName -ErrorAction SilentlyContinue -FilterHashtable @{
                LogName = 'System'; Id = 201..209 } |
                Where-Object ProviderName -Match 'Kdcsvc|Kerberos-Key-Distribution' |
                Select-Object MachineName, @{ n = 'Time'; e = { $_.TimeCreated } }, Id, Message
        }) 'kdc_events.csv'

    $servers = Get-ADComputer -Filter "OperatingSystem -like '*Server*'"
    Save-Rows ($servers | ForEach-Object {
            $machine = $_.Name
            Get-CimInstance Win32_Service -ComputerName $machine -ErrorAction SilentlyContinue |
                Where-Object StartName -Like "*$($domain.NetBIOSName)\*" |
                ForEach-Object {
                    [pscustomobject]@{
                        SamAccountName = ($_.StartName -split '\\')[-1]
                        RunsOn         = $machine
                    }
                }
        }) 'services.csv'

    # What people notice when an account stops is not in the directory. Somebody writes it down.
    Save-Rows ($objects | ForEach-Object {
            [pscustomobject]@{ SamAccountName = $_.sAMAccountName; WhenItStops = ''; MakerNote = '' }
        }) 'notes.csv'
    # Results of the one-account trials are added here by hand.
    Set-Content (Join-Path $OutputFolder 'trials.csv') 'SamAccountName,Result'
}

if ($MyInvocation.InvocationName -ne '.') { Invoke-Collection }
