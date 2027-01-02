"""PowerShell for the accounts a run names, and for no others."""

from .etype import EXCEPTION, NEW


def quote(text: str) -> str:
    return "'" + text.replace("'", "''") + "'"


def _short(item: dict) -> str:
    return item["account"].rstrip("$")


def _set(item: dict, value: int) -> str:
    found = f"(Get-ADObject -LDAPFilter '(sAMAccountName={item['account']})')"
    return (f"Set-ADObject -Identity {found}"
            f" -Replace @{{'msDS-SupportedEncryptionTypes'={value}}}")


def item_lines(item: dict) -> list:
    """The lines for one row of the proof. They run with -WhatIf."""
    name = item["account"]
    look = (f"Get-ADObject -LDAPFilter '(sAMAccountName={name})' "
            "-Properties msDS-SupportedEncryptionTypes, pwdLastSet, operatingSystem")
    if item["cause"] == "old_password":
        again = ", ".join(item["runs_on"]) or "every place that uses it"
        return [look,
                f"Set-ADAccountPassword -Identity {quote(name)} -Reset -NewPassword "
                f"(Read-Host -AsSecureString 'New password for {name}') -WhatIf",
                f"# Then enter the new password on: {again}"]
    if item["verdict"] == "exception":
        return [look, f"{_set(item, EXCEPTION)} -WhatIf   # 0x{EXCEPTION:02X}, this account only"]
    if item["cause"] == "device":
        return [look, f"{_set(item, NEW)} -WhatIf   # the trial: 0x{NEW:02X}",
                "klist purge   # on the machine you test from, so that it asks for a new ticket",
                "# Did it fail? Clear the value again: Set-ADObject ... -Clear "
                "msDS-SupportedEncryptionTypes"]
    return ["Get-ADComputer -Filter \"OperatingSystem -like '*2003*'\" "
            "-Properties OperatingSystem, LastLogonDate",
            "# No command helps: replace the machine or take it out of the domain."]


def changed(client: dict, choice: int) -> list:
    """The accounts this client's night writes to."""
    out = []
    for item in client["accounts"]:
        if choice > 1 and item["renewed"]:
            out.append((item, "renew"))
        elif choice == 3 and item["trial"] == "works":
            out.append((item, "new"))
        elif choice == 3 and item["trial"] == "fails":
            out.append((item, "exception"))
    # Accounts that never stop today are left alone, even when their password is old.
    return [(i, kind) for i, kind in out if kind != "renew" or i["seen_old"] or not i["lines"]]


def _header(client: dict, title: str) -> list:
    return [f"# {client['name']} ({client['domain']}): {title}",
            "# Written from the table of Monday 4 January 2027. Invented domain.",
            "$ErrorActionPreference = 'Stop'", "Import-Module ActiveDirectory", ""]


def scripts(client: dict, choice: int) -> dict:
    """change, undo and check for one client, or an empty dict when nothing is written."""
    done = changed(client, choice)
    if not done:
        return {}
    saved = f".\\{client['key']}-before.csv"
    names = ", ".join(quote(i["account"]) for i, _ in done)
    change = _header(client, "the change") + [
        "# Nothing is changed until you delete the next line.",
        "$WhatIfPreference = $true", "",
        f"$names = {names}",
        "# Save what each account says now, once.",
        f"if (-not (Test-Path {saved})) {{",
        "    $names | ForEach-Object {",
        "        Get-ADObject -LDAPFilter \"(sAMAccountName=$_)\" -Properties sAMAccountName, "
        "msDS-SupportedEncryptionTypes, pwdLastSet",
        "    } | Select-Object sAMAccountName, msDS-SupportedEncryptionTypes, pwdLastSet |",
        f"        Export-Csv -Path {saved} -NoTypeInformation -WhatIf:$false",
        "}",
        "function Read-NewPassword([string]$Name) {",
        "    if ($WhatIfPreference) { return [securestring]::new() }",
        "    Read-Host -AsSecureString \"New password for $Name\"",
        "}", "",
    ]
    for item, kind in done:
        if kind == "renew":
            again = ", ".join(item["runs_on"]) or "every place that uses it"
            change += [f"# {_short(item)}: renew the password. Enter it also on: {again}.",
                       f"Set-ADAccountPassword -Identity {quote(item['account'])} -Reset "
                       f"-NewPassword (Read-NewPassword {quote(item['account'])})"]
        elif kind == "new":
            change += [f"# {_short(item)}: passed the trial on the new encryption.",
                       _set(item, NEW)]
        else:
            change += [f"# {_short(item)}: failed the trial. Old encryption for this account only.",
                       _set(item, EXCEPTION)]
    undo = [
        "param([string[]]$Only, [switch]$KeepOldEncryption)",
        "# Before the update: run as it is, and each account says again what it said.",
        "# After the update an empty value means the newer encryption. Then run it with",
        "# -KeepOldEncryption -Only <the account that fails>. A renewed password stays renewed.",
    ] + _header(client, "the way back") + [
        "$WhatIfPreference = $true",
        f"foreach ($row in Import-Csv {saved}) {{",
        "    if ($Only -and $row.sAMAccountName -notin $Only) { continue }",
        "    $object = Get-ADObject -LDAPFilter \"(sAMAccountName=$($row.sAMAccountName))\"",
        "    $old = $row.'msDS-SupportedEncryptionTypes'",
        "    if ($KeepOldEncryption) {",
        "        Set-ADObject -Identity $object -Replace "
        f"@{{'msDS-SupportedEncryptionTypes'={EXCEPTION}}}",
        "    } elseif ($old) {",
        "        Set-ADObject -Identity $object -Replace "
        "@{'msDS-SupportedEncryptionTypes'=[int]$old}",
        "    } else {",
        "        Set-ADObject -Identity $object -Clear 'msDS-SupportedEncryptionTypes'",
        "    }",
        "}",
    ]
    check = _header(client, "the check the next morning (reads only)") + [
        f"$names = {names}",
        "$names | ForEach-Object {",
        "    Get-ADObject -LDAPFilter \"(sAMAccountName=$_)\" -Properties "
        "msDS-SupportedEncryptionTypes, pwdLastSet",
        "} | Format-Table Name, msDS-SupportedEncryptionTypes, pwdLastSet",
        "",
        "# Refusals and warnings about the old encryption, events 201 to 209.",
        "foreach ($dc in (Get-ADDomainController -Filter *).HostName) {",
        "    Get-WinEvent -ComputerName $dc -ErrorAction SilentlyContinue -FilterHashtable @{",
        "        LogName = 'System'; Id = 201..209; StartTime = (Get-Date).AddHours(-12) } |",
        "        Where-Object ProviderName -Match 'Kdcsvc|Kerberos-Key-Distribution'",
        "}",
        "",
        "# Microsoft's script (github.com/microsoft/Kerberos-Crypto), in the same folder.",
        ".\\Get-KerbEncryptionUsage.ps1 -SearchScope AllKdcs -Since (Get-Date).AddHours(-12) |",
        "    Where-Object Target -In $names |",
        "    Format-Table Time, Source, Target, Ticket, SessionKey",
    ]
    return {"change": "\n".join(change) + "\n", "undo": "\n".join(undo) + "\n",
            "check": "\n".join(check) + "\n"}
