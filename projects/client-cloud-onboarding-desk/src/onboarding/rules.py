"""Readiness checks over a discovery export. Every finding carries its own fix."""
import copy
import ipaddress
import re

WORKSTREAMS = ("Identity", "Network", "Servers", "Mail", "Files")
MAILBOX_LIMIT_GB = 100  # Exchange Online Plan 2 primary mailbox
PATH_LIMIT = 400  # SharePoint Online file path limit, characters
UNROUTABLE = (".local", ".lan", ".internal", ".corp")
END_OF_SUPPORT = {"Windows Server 2012 R2": "10 October 2023", "Windows Server 2012": "10 October 2023",
                  "Windows Server 2008 R2": "14 January 2020"}
CANDIDATE_RANGES = [f"10.{n}.0.0/16" for n in range(50, 250, 10)]


def ps(value: str) -> str:
    """Single-quoted PowerShell literal. Discovery files are untrusted input."""
    return "'" + re.sub("(['‘’‚‛])", r"\1\1", re.sub(r"[\r\n]", " ", str(value))) + "'"


def validate(d: dict) -> dict:
    """Reject a discovery export the checks cannot read, naming the field."""
    shape = {"users": {"name": str, "sam": str, "upn": str, "mail": list, "mfa": bool, "last_signin_days": int,
                       "admin": bool, "mailbox_gb": (int, float)},
             "servers": {"name": str, "role": str, "os": str},
             "shares": {"name": str, "gb": (int, float), "everyone": bool, "longest_path": int}}
    if not isinstance(d, dict) or not isinstance(d.get("client"), str):
        raise TypeError("client must be a name")
    for key, fields in shape.items():
        rows = d.get(key)
        if not isinstance(rows, list) or len(rows) > 500:
            raise ValueError(f"{key} must be a list of at most 500 rows")
        for i, row in enumerate(rows):
            for field, kind in fields.items():
                if not isinstance(row, dict) or not isinstance(row.get(field), kind):
                    raise TypeError(f"{key}[{i}].{field} is missing or has the wrong type")
    if not all(isinstance(a, str) for u in d["users"] for a in u["mail"]):
        raise ValueError("users[].mail must be a list of addresses")
    mail, net = d.get("mail"), d.get("network")
    if not (isinstance(mail, dict) and isinstance(mail.get("domain"), str) and isinstance(mail.get("spf"), str)
            and isinstance(mail.get("retention_policy"), bool)
            and re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", mail["domain"])):
        raise ValueError("mail needs domain, spf and retention_policy")
    if not isinstance(net, dict) or not isinstance(net.get("vpn_ike"), int):
        raise TypeError("network needs office, azure_vnet, aws_vpc and vpn_ike")
    for field in ("office", "azure_vnet", "aws_vpc"):
        try:
            if ipaddress.ip_network(str(net.get(field))).version != 4:
                raise ValueError
        except ValueError:
            raise ValueError(f"network.{field} is not an IPv4 range") from None
    return d


def free_range(net: dict) -> str:
    used = [ipaddress.ip_network(net[k]) for k in ("office", "azure_vnet", "aws_vpc")]
    for candidate in CANDIDATE_RANGES:
        if not any(ipaddress.ip_network(candidate).overlaps(n) for n in used):
            return candidate
    return "172.20.0.0/16"


def _finding(fid, stream, blocker, title, why, action, script=""):
    return {"id": fid, "workstream": stream, "blocker": blocker, "title": title, "why": why, "action": action,
            "script": script}


def assess(d: dict) -> list[dict]:
    out = []
    domain = d["mail"]["domain"]
    owners: dict[str, list[str]] = {}
    for u in d["users"]:
        for a in u["mail"]:
            owners.setdefault(a.lower(), []).append(u["sam"])
        sam = u["sam"]
        if u["upn"].lower().endswith(UNROUTABLE):
            new = u["upn"].split("@")[0] + "@" + domain
            out.append(_finding(f"upn:{sam}", "Identity", True, f"{u['name']} signs in as {u['upn']}",
                                "Microsoft 365 cannot use a sign-in name on a private suffix.",
                                f"Change the sign-in name to {new} before directory sync.",
                                f"Set-ADUser -Identity {ps(sam)} -UserPrincipalName {ps(new)} -WhatIf"))
        if not u["mfa"]:
            out.append(_finding(f"mfa:{sam}", "Identity", True, f"{u['name']} has no multi-factor sign-in",
                                "A migrated mailbox without it is open to password theft.",
                                "Add to the MFA rollout group and confirm registration.",
                                f"Add-ADGroupMember -Identity 'MFA-Rollout' -Members {ps(sam)} -WhatIf"))
        if u["last_signin_days"] > 90:
            out.append(_finding(f"stale:{sam}", "Identity", False,
                                f"{u['name']} has not signed in for {u['last_signin_days']} days",
                                "Unused accounts still cost a licence and can still be attacked.",
                                "Confirm with the client, then disable before sync.",
                                f"Disable-ADAccount -Identity {ps(sam)} -WhatIf"))
        if u["admin"] and u["mailbox_gb"] > 0:
            out.append(_finding(f"admin:{sam}", "Identity", False, f"{u['name']} reads mail with an admin account",
                                "One phishing message would hand over the whole tenant.",
                                "Create a separate admin account with no mailbox.",
                                f"New-ADUser -Name {ps('adm-' + sam)} -SamAccountName {ps('adm-' + sam)} "
                                "-Enabled $false -WhatIf"))
        if u["mailbox_gb"] > MAILBOX_LIMIT_GB:
            out.append(_finding(f"mailbox:{sam}", "Mail", True,
                                f"{u['name']}'s mailbox is {u['mailbox_gb']} GB",
                                f"The target mailbox holds {MAILBOX_LIMIT_GB} GB, so the move would fail.",
                                "Move older mail to an online archive first.",
                                f"Enable-Mailbox -Identity {ps(sam)} -Archive -WhatIf"))
    for address, sams in sorted(owners.items()):
        if len(sams) > 1:
            keep = next((s for s in sams if address.split("@")[0] == s), sams[0])
            out.append(_finding(f"dup:{address}", "Identity", True, f"{address} is on {len(sams)} accounts",
                                "Directory sync rejects a duplicate address and the account does not appear.",
                                f"Keep it on {keep} and remove it from the others.",
                                "\n".join(f"Set-ADUser -Identity {ps(s)} -Remove @{{proxyAddresses={ps('smtp:' + address)}}}"
                                          " -WhatIf" for s in sams if s != keep)))
    net = d["network"]
    office = ipaddress.ip_network(net["office"])
    for key, label in (("azure_vnet", "Azure network"), ("aws_vpc", "AWS network")):
        if office.overlaps(ipaddress.ip_network(net[key])):
            out.append(_finding(f"overlap:{key}", "Network", True, f"The {label} and the office both use {net[key]}",
                                "Traffic cannot be routed between two networks with the same addresses.",
                                f"Build the {label} on {free_range(net)} instead."))
    if net["vpn_ike"] < 2:
        out.append(_finding("ike", "Network", True, "The office firewall only speaks IKEv1",
                            "The planned route-based cloud VPN gateway needs IKEv2.",
                            "Enable IKEv2 on the firewall and test the tunnel before cutover."))
    for s in d["servers"]:
        if s["os"] in END_OF_SUPPORT:
            out.append(_finding(f"eos:{s['name']}", "Servers", True, f"{s['name']} runs {s['os']}",
                                f"Security updates ended on {END_OF_SUPPORT[s['os']]}.",
                                "Build a supported replacement and move the role to it."))
    if not d["mail"]["retention_policy"]:
        out.append(_finding("retention", "Mail", True, "No mail retention policy exists for the new tenant",
                            "Investment firms must keep business mail; moving first can lose it.",
                            "Agree the period with compliance and apply it before the first mailbox moves.",
                            "New-RetentionCompliancePolicy -Name 'Books-and-records' -ExchangeLocation All -WhatIf\n"
                            "# Add the retention rule with the period compliance signs off."))
    if "include:spf.protection.outlook.com" not in d["mail"]["spf"]:
        out.append(_finding("spf", "Mail", True, "The SPF record does not allow Microsoft 365 to send",
                            "Mail sent after cutover would be rejected or marked as spam.",
                            f"Change the TXT record for {domain} to: v=spf1 include:spf.protection.outlook.com -all"))
    for s in d["shares"]:
        if s["everyone"]:
            out.append(_finding(f"everyone:{s['name']}", "Files", True, f"{s['name']} is open to Everyone",
                                "Copying it as it is would publish it to the whole tenant.",
                                "Replace Everyone with a named group before copying.",
                                f"Revoke-SmbShareAccess -Name {ps(s['name'])} -AccountName 'Everyone' -WhatIf"))
        if s["longest_path"] > PATH_LIMIT:
            out.append(_finding(f"path:{s['name']}", "Files", True,
                                f"{s['name']} has paths of {s['longest_path']} characters",
                                f"SharePoint rejects paths over {PATH_LIMIT} characters, so files would be left behind.",
                                "Shorten the deepest folders, then scan again."))
    return out


def fix(d: dict, fid: str) -> dict:
    """The discovery as it would read once this finding's action is done."""
    d = copy.deepcopy(d)
    kind, _, key = fid.partition(":")
    users = {u["sam"]: u for u in d["users"]}
    if kind in ("upn", "mfa", "stale", "admin", "mailbox"):
        u = users[key]
        if kind == "upn":
            u["upn"] = u["upn"].split("@")[0] + "@" + d["mail"]["domain"]
        elif kind == "mfa":
            u["mfa"] = True
        elif kind == "stale":
            d["users"].remove(u)
        elif kind == "admin":
            u["mailbox_gb"] = 0
            u["mail"] = []
        else:
            u["mailbox_gb"] = MAILBOX_LIMIT_GB - 20
    elif kind == "dup":
        sharing = [u for u in d["users"] if key in [a.lower() for a in u["mail"]]]
        keep = next((u for u in sharing if key.split("@")[0] == u["sam"]), sharing[0])
        for u in sharing:
            if u is not keep:
                u["mail"] = [a for a in u["mail"] if a.lower() != key]
    elif kind == "overlap":
        d["network"][key] = free_range(d["network"])
    elif kind == "ike":
        d["network"]["vpn_ike"] = 2
    elif kind == "eos":
        next(s for s in d["servers"] if s["name"] == key)["os"] = "Windows Server 2022"
    elif kind == "retention":
        d["mail"]["retention_policy"] = True
    elif kind == "spf":
        d["mail"]["spf"] = "v=spf1 include:spf.protection.outlook.com -all"
    elif kind == "everyone":
        next(s for s in d["shares"] if s["name"] == key)["everyone"] = False
    elif kind == "path":
        next(s for s in d["shares"] if s["name"] == key)["longest_path"] = PATH_LIMIT - 40
    return d
