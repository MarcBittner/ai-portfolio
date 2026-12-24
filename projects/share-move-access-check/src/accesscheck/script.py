"""Writes the PnP PowerShell that sets the planned permissions on empty folders, before a file is moved."""
from .engine import LEVELS, Wave


def q(text: str) -> str:
    # PowerShell also ends a string at a curly quote.
    for mark in "'\u2018\u2019\u201a\u201b":
        text = text.replace(mark, mark * 2)
    return f"'{text}'"


HEAD = """#Requires -Modules PnP.PowerShell
# Sets the permissions of this wave on empty folders. Run it before the files are moved,
# and move the files with the option to copy permissions switched off.
# Run it as a site collection administrator who may also create Entra groups.
# Read, Contribute and Full Control are the names on an English site. Change them on a site in another language.
param(
  [Parameter(Mandatory)] [string] $SiteUrl,
  [Parameter(Mandatory)] [string] $ClientId,
  [Parameter(Mandatory)] [string] $GroupOwner
)
$ErrorActionPreference = 'Stop'
Connect-PnPOnline -Url $SiteUrl -Interactive -ClientId $ClientId
$tenant = Get-PnPTenantId

function Get-GroupLogin([string] $Name) {
  $found = @(Get-PnPEntraIDGroup | Where-Object { $_.DisplayName -eq $Name })
  if ($found.Count -ne 1) { throw "Expected one Entra group named $Name, found $($found.Count). Nothing was opened to it." }
  "c:0t.c|$tenant|$($found[0].Id)"
}

function Confirm-NewGroup([string] $Name, [string[]] $People) {
  $found = Get-PnPEntraIDGroup | Where-Object { $_.DisplayName -eq $Name }
  if (-not $found) {
    # Microsoft Graph takes at most 20 members when it creates a group. The others are added after that.
    $first = @($People | Select-Object -First 20)
    $made = New-PnPEntraIDGroup -DisplayName $Name -MailNickname $Name -Description 'Created for the file share move' -IsSecurityEnabled -Owners $GroupOwner -Members $first
    foreach ($person in @($People | Select-Object -Skip 20)) { Add-PnPEntraIDGroupMember -Identity $made.Id -Users $person }
    return
  }
  $now = @(Get-PnPEntraIDGroupMember -Identity $Name | ForEach-Object { $_.UserPrincipalName })
  if (Compare-Object $now $People) { throw "The group $Name is already there with other members. Nothing was opened to it." }
}
"""


def write(w: Wave) -> str:
    out = [HEAD]
    new = [g for u in w.units if u.unique for g in u.grants if g.new]
    if new:
        out.append("# New groups. One that is already there must have the same members.")
    for g in new:
        people = [p.new_login for p in w.d.people if w.d.bit[p.login] & g.members]
        out.append(f"Confirm-NewGroup {q(g.who)} @({', '.join(q(p) for p in people)})")
    used = list(dict.fromkeys(g.who for u in w.units if u.unique for g in u.grants))
    out.append("\n# Every group is looked up first, so a missing one stops the script before a permission changes.\n$login = @{}")
    out += [f"$login[{q(n)}] = Get-GroupLogin {q(n)}" for n in used]
    tops = [u for u in w.units if not u.parent]
    titles: dict[str, str] = {}
    for u in tops:
        base = u.path.split("\\")[-1].strip(":") or "Files"
        titles[u.path], n = base, 2
        while list(titles.values()).count(titles[u.path]) > 1:
            titles[u.path], n = f"{base} {n}", n + 1
    for u in w.units:
        if not u.unique or u.folder.is_file:
            continue
        top = next(t for t in tops if u is t or u.path.lower().startswith(t.path.lower() + "\\"))
        lib = titles[top.path]
        out.append(f"\n# {u.path}")
        if u is top:
            out.append(f"if (-not (Get-PnPList -Identity {q(lib)})) {{ New-PnPList -Title {q(lib)} -Url {q(lib)} -Template DocumentLibrary | Out-Null }}")
            out.append(f"Set-PnPList -Identity {q(lib)} -ResetRoleInheritance | Out-Null\nSet-PnPList -Identity {q(lib)} -BreakRoleInheritance | Out-Null")
            out += [f"Set-PnPListPermission -Identity {q(lib)} -User $login[{q(g.who)}] -AddRole {q(LEVELS[g.level])}" for g in u.grants]
            continue
        inside = u.path[len(top.path) + 1:].replace("\\", "/")
        out.append(f"$folder = Resolve-PnPFolder -SiteRelativePath {q(lib + '/' + inside)}")
        for i, g in enumerate(u.grants):
            out.append(f"Set-PnPFolderPermission -List {q(lib)} -Identity $folder -User $login[{q(g.who)}] -AddRole {q(LEVELS[g.level])}{'' if i else ' -ClearExisting'}")
        if not u.grants:
            out.append(f"throw {q('Nobody may open ' + u.path + '. Decide who owns it before the move.')}")
    return "\n".join(out) + "\n"
