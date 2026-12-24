"""Turn the exports into findings: one for each place that still depends on the old server."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from . import readers
from .names import Names, Record, Server, collect
from .readers import DAY, NEVER, OPTION, Unreadable

SOURCES = {
    "dhcp": "DHCP export",
    "gpo": "Group Policy report",
    "zone": "DNS zone",
    "nps": "Network Policy Server export",
    "firewall": "Firewall configuration",
    "devices": "Device list",
    "roles": "Installed roles",
    "fsmo": "Operation masters",
}
HOUR = 3600
MOST = 2000


class TooMany(ValueError):
    """More findings than a person can work through. The message is shown to the reader."""


@dataclass(frozen=True)
class Finding:
    key: str
    source: str
    place: str
    value: str
    how: str  # name, address, alias, or role for a service that runs on the server itself
    breaks: str
    level: str = "stops"  # stops, weaker or cleanup
    wait: int = 0
    wait_why: str = ""
    by_hand: bool = False
    new: str = ""
    change: str = ""
    check: str = ""
    undo: str = ""
    follows: str = ""


@dataclass
class Read:
    names: Names
    findings: dict[str, Finding] = field(default_factory=dict)
    errors: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    installed: set[str] | None = None


def quote(text: str) -> str:
    """One PowerShell string. PowerShell also ends a string at the curly quotes, so those are doubled as well."""
    flat = "".join(c if c.isprintable() else " " for c in text)
    return "'" + re.sub("(['\u2018\u2019\u201a\u201b])", r"\1\1", flat) + "'"


def find(files: dict[str, str], old: Server, new: Server) -> Read:
    parsed: dict[str, object] = {}
    errors: dict[str, str] = {}
    for source, text in files.items():
        try:
            reader = readers.READERS[source]
            parsed[source] = reader(text, old.domain) if source == "zone" else reader(text)
        except Unreadable as error:
            errors[source] = str(error)
    records: list[Record] = parsed.get("zone", [])
    out = Read(collect(old, records), errors=errors)
    work = _Work(out, old, new, parsed)
    for source, step in work.steps().items():
        if source in parsed:
            step(parsed[source])
    if "roles" in parsed:
        out.installed = set(parsed["roles"])
    own = {r.value for r in records if r.type == "A" and r.owner == old.fqdn}
    if own and old.ip not in own:
        out.warnings.append(f"The DNS zone says {old.fqdn} is {', '.join(sorted(own))}, not {old.ip}.")
    return out


class _Work:
    def __init__(self, out: Read, old: Server, new: Server, parsed: dict[str, object]):
        self.out, self.old, self.new_server, self.parsed = out, old, new, parsed
        self.seen: dict[str, int] = {}

    def steps(self) -> dict[str, Callable]:
        # The zone comes first, because other findings can follow one of its records.
        return {"zone": self.zone, "roles": self.roles, "fsmo": self.fsmo, "dhcp": self.dhcp, "gpo": self.gpo,
                "firewall": self.firewall, "devices": self.devices, "nps": self.nps}

    def add(self, finding: Finding) -> None:
        n = self.seen[finding.key] = self.seen.get(finding.key, 0) + 1
        key = finding.key if n == 1 else f"{finding.key} #{n}"
        if len(self.out.findings) >= MOST:
            raise TooMany(f"These files hold more than {MOST:,} uses of the old server. Check them in parts.")
        self.out.findings[key] = replace(finding, key=key)

    def new(self, text: str) -> str:
        """The same text with the new server in place of the old one. An alias stays as it is."""
        for use in self.out.names.uses(text):
            if use.how == "address":
                word = self.new_server.ip
            elif use.how == "name":
                word = self.new_server.fqdn if "." in use.text else self.new_server.name
            else:
                continue
            text = re.sub(rf"(?<![\w.-]){re.escape(use.text)}(?![\w-]|\.\w)", lambda _, w=word: w, text)
        return text

    def follows(self, alias: str) -> str:
        """The DNS record that has to change for this alias, at the end of any chain of aliases."""
        record = self.out.names.roots[alias]
        return f"zone:{record.owner}:{record.type}"

    def reference(self, finding: Finding) -> None:
        """Add a finding for a value, if it names the old server at all."""
        uses = self.out.names.uses(finding.value)
        if not uses:
            return
        direct = next((u for u in uses if u.how != "alias"), None)
        if direct:
            self.add(replace(finding, how=direct.how, new=self.new(finding.value)))
        else:
            self.add(replace(finding, how="alias", follows=self.follows(uses[0].alias), change="", undo="",
                             by_hand=False, wait=0, wait_why=""))

    def zone(self, records: list[Record]) -> None:
        old, names = self.old, self.out.names
        zone = quote(old.domain)
        alike: dict[tuple[str, str], list[Record]] = {}
        for r in records:
            alike.setdefault((r.owner, r.type), []).append(r)
        for r in records:
            hit = (r.type == "A" and r.value == old.ip) or (
                r.type != "A" and (r.value == old.fqdn or r.value in names.aliases)
            )
            if not hit:
                continue
            short = "@" if r.owner == old.domain.lower() else r.owner.removesuffix("." + old.domain.lower())
            others = [o for o in alike[r.owner, r.type] if o.value != r.value
                      and o.value != old.ip and o.value != old.fqdn and o.value not in names.aliases]
            own = r.owner == old.fqdn and r.type == "A"
            automatic = r.type in ("SRV", "NS", "SOA") or own or short in ("@", "gc._msdcs", "DomainDnsZones".lower(),
                                                                         "ForestDnsZones".lower())
            how = "name" if own else "address" if r.type == "A" else "name" if r.value == old.fqdn else "alias"
            place = f"{short} ({r.type} record)"
            wait_why = f"computers keep the old answer for up to {span(r.ttl)}, the record's TTL"
            if automatic and (others or own or r.type == "SOA"):
                check = f"Resolve-DnsName {quote(r.owner)} -Type {r.type}"
                self.add(Finding(f"zone:{r.owner}:{r.type}", "zone", place, r.text, how,
                                 "Nothing stops. The entry is left over once the server is gone.", "cleanup",
                                 check=check))
                continue
            target = self.new_server.ip if r.type == "A" else self.new_server.fqdn
            finding = Finding(
                f"zone:{r.owner}:{r.type}", "zone", place, r.text, how,
                f"{r.owner} is not found, and so is everything that uses this name." if r.type in ("A", "CNAME")
                else f"The only {r.type} entry for {r.owner} leads to a server that is gone.",
                "weaker" if others else "stops", r.ttl, wait_why, new=target,
                check=f"Resolve-DnsName {quote(r.owner)} -Type {r.type}",
            )
            if how == "alias":
                self.add(replace(finding, follows=self.follows(r.value), wait=0, wait_why="", new=""))
                continue
            if r.type in ("A", "CNAME"):
                kind = "-A -IPv4Address" if r.type == "A" else "-CName -HostNameAlias"

                def put(value: str, kind: str = kind, short: str = short) -> str:
                    return f"Add-DnsServerResourceRecord -ZoneName {zone} -Name {quote(short)} {kind} {quote(value)}"

                def drop(value: str, type_: str = r.type, short: str = short) -> str:
                    return (f"Remove-DnsServerResourceRecord -ZoneName {zone} -Name {quote(short)} -RRType {type_} "
                            f"-RecordData {quote(value)} -Force")

                was, now = (r.value, target) if r.type == "A" else (r.value + ".", target + ".")
                change = f"{drop(was)}\n{put(now)}"
                if r.type == "CNAME":
                    change += (f"\n# So that file shares on the new server answer to this name\n"
                               f"netdom computername {self.new_server.name} /add:{r.owner}")
                undo = f"{drop(now)}\n{put(was)}"
                if r.type == "CNAME":
                    undo += f"\nnetdom computername {self.new_server.name} /remove:{r.owner}"
                finding = replace(finding, change=change, undo=undo)
            else:
                finding = replace(finding, change=f"Edit the {r.type} record of {r.owner} so it leads to {target}.")
            self.add(finding)
        self._new_server_is_ready(records)

    def _new_server_is_ready(self, records: list[Record]) -> None:
        """Settings and roles move to the new server, so it has to be what the old one is in the zone."""
        old, new, domain = self.old, self.new_server, self.old.domain.lower()
        for type_, owner, what, breaks in (
            ("NS", domain, "a DNS server", "Every DNS setting that moves there would find no names."),
            ("SRV", f"_ldap._tcp.{domain}", "a domain controller",
             "It could not answer sign-ins or take over an operation master."),
        ):
            listed = {r.value for r in records if r.type == type_ and r.owner == owner}
            if old.fqdn in listed and new.fqdn not in listed:
                self.add(Finding(
                    f"zone:new:{type_}", "zone", f"No {type_} record for {new.name} at {owner}",
                    f"no {type_} record for {new.fqdn}", "role",
                    f"{new.name} is not {what} yet, says the zone. {breaks}",
                    change=(f"# On {new.name}\nInstall-WindowsFeature AD-Domain-Services,DNS -IncludeManagementTools\n"
                            f"Install-ADDSDomainController -DomainName {quote(old.domain)} -InstallDns"),
                    check=f"Resolve-DnsName {quote(owner)} -Type {type_}\nrepadmin /replsummary",
                    undo=f"# On {new.name}\nUninstall-ADDSDomainController"))

    def _others_answer(self, prefix: str, type_: str) -> bool:
        records: list[Record] = self.parsed.get("zone", [])
        return any(r.type == type_ and r.owner.startswith(prefix) and r.value != self.old.fqdn
                   and r.value not in self.out.names.aliases for r in records)

    def roles(self, roles: dict[str, tuple[str, int]]) -> None:
        old, new = self.old.name, self.new_server.name
        o, n = quote(old), quote(new)
        known = {
            "DHCP": ("No device gets an address once its lease runs out.",
                     (f"Export-DhcpServer -ComputerName {o} -File 'C:\\Move\\dhcp.xml' -Leases\n"
                     f"Invoke-Command -ComputerName {o} {{ Stop-Service DHCPServer; "
                     "Set-Service DHCPServer -StartupType Disabled }\n"
                     f"Install-WindowsFeature DHCP -ComputerName {n} -IncludeManagementTools\n"
                     f"Import-DhcpServer -ComputerName {n} -File 'C:\\Move\\dhcp.xml' -BackupPath 'C:\\Move\\b' -Leases\n"
                     f"Add-DhcpServerInDC -DnsName {quote(self.new_server.fqdn)}"),
                     f"Get-DhcpServerv4ScopeStatistics -ComputerName {n}",
                     (f"Invoke-Command -ComputerName {n} {{ Stop-Service DHCPServer }}\n"
                     f"Invoke-Command -ComputerName {o} {{ Set-Service DHCPServer -StartupType Automatic; "
                     "Start-Service DHCPServer }")),
            "FS-FileServer": ("Shared folders on this server cannot be opened.",
                              (f"robocopy '\\\\{old}\\D$\\Shares' '\\\\{new}\\D$\\Shares' "
                              "/MIR /COPYALL /R:1 /W:1 /LOG:C:\\Move\\copy.log\n"
                              "# Then create the same shares and share rights on the new server"),
                              f"Get-SmbShare -CimSession {n}", "Point the names back. Copy newer files back first."),
            "NPAS": ("Wi-Fi and VPN sign-in is refused, because no server answers the RADIUS question.",
                     (f"Invoke-Command -ComputerName {o} {{ Export-NpsConfiguration -Path 'C:\\Move\\nps.xml' }}\n"
                     "# The file holds the shared secrets in plain text. Move it to the new server, leave no copy.\n"
                     f"Invoke-Command -ComputerName {n} {{ Import-NpsConfiguration -Path 'C:\\Move\\nps.xml'; "
                     "Remove-Item 'C:\\Move\\nps.xml' }\n"
                     "netsh nps add registeredserver "
                     f"domain={self.old.domain} server={self.new_server.fqdn}"),
                     "Sign in to Wi-Fi with one test device that already uses the new server.",
                     "Leave the old service running until the last device has moved."),
            "Print-Services": ("Shared printers on this server disappear.",
                               (f"printbrm -b -s \\\\{old} -f C:\\Move\\printers.printerExport\n"
                               f"printbrm -r -s \\\\{new} -f C:\\Move\\printers.printerExport"),
                               f"Get-Printer -ComputerName {n}", "Point the printer policy back to the old server."),
            "UpdateServices": ("PCs get no Windows updates and report no state.",
                               ("Set up the update service on the new server as a replica of the old one, "
                               "let it sync, then make it stand alone."),
                               "Get-WsusServer | Get-WsusComputer -All | Measure-Object",
                               "Point the update policy back to the old server."),
            "Web-Server": ("Web sites on this server stop answering.",
                           "Move each site, its bindings and its certificate to the new server.",
                           "Open each site by its name.", "Point the name back."),
            "ADCS-Cert-Authority": ("No certificate is issued or renewed, and revocation lists run out.",
                                    ("Back up the certification authority with its key and restore it on the new server. "
                                    "A domain controller cannot be demoted while it holds this role."),
                                    "certutil -ping", "Restore the backup on the old server."),
            "Hyper-V": ("Every virtual machine on this host stops.",
                        "Move each virtual machine to another host.", "Get-VM", "Move the machines back."),
        }
        plumbing = ("FileAndStorage-Services", "File-Services", "Storage-Services", "NPAS-", "RSAT", "NET-", "WoW64",
                    "PowerShell", "Windows-Defender", "Windows-Server-Backup", "GPMC", "SNMP", "XPS", "System-Data",
                    "BitLocker", "EnhancedStorage", "WAS", "Telnet-Client", "RDC", "Windows-Internal-Database")
        for name, (shown, depth) in roles.items():
            place = f"{shown} on {old}"
            if name in ("AD-Domain-Services", "DNS"):
                if f"zone:new:{'SRV' if name.startswith('AD') else 'NS'}" in self.out.findings:
                    continue
                other = self._others_answer("_ldap._tcp", "SRV") if name.startswith("AD") else (
                    self._others_answer(self.old.domain.lower(), "NS"))
                what = "Sign-in to the domain" if name.startswith("AD") else "Name lookup in the domain"
                self.add(Finding(
                    f"role:{name}", "roles", place, name, "role",
                    f"Nothing stops. The zone lists another server that does this too. {what} goes on there."
                    if other else f"{what} fails. The zone shows no other server that does it.",
                    "cleanup" if other else "stops",
                    change="" if other else f"Add this role to {new} and wait until it has a full copy.",
                    check="dcdiag /e /q\nrepadmin /replsummary"))
            elif name in known:
                breaks, change, check, undo = known[name]
                self.add(Finding(f"role:{name}", "roles", place, name, "role", breaks,
                                 change=change, check=check, undo=undo))
            elif depth == 0 and not name.startswith(plumbing):
                self.add(Finding(f"role:{name}", "roles", place, name, "role",
                                 "This tool does not know the role, so a person has to say what uses it.",
                                 change=f"Find out who uses {shown} and move it or remove it."))

    def fsmo(self, holders: dict[str, str]) -> None:
        effect = {
            "pdc": "Password changes, lockouts and the domain clock lose their reference server.",
            "rid pool manager": "New accounts can no longer be made once the other servers use up their numbers.",
            "schema master": "The directory schema cannot be extended.",
            "domain naming master": "No domain can be added or removed.",
            "infrastructure master": "Names of members from other domains go stale.",
        }
        move = "Move-ADDirectoryServerOperationMasterRole -Identity {} -OperationMasterRole {}"
        for role, holder in holders.items():
            if self.out.names.uses(holder):
                shown, command = readers.FSMO[role]
                self.add(Finding(f"fsmo:{role}", "fsmo", shown, holder, "name", effect[role],
                                 new=self.new_server.fqdn, change=move.format(quote(self.new_server.name), command),
                                 check="netdom query fsmo", undo=move.format(quote(self.old.name), command)))

    def dhcp(self, server: readers.Dhcp) -> None:
        for option in server.options:
            using = [s for s in server.scopes if s.active and all(o.id != option.id for o in s.options)]
            self._option(option, "server", "Server options", using, "")
        for scope in server.scopes:
            for option in scope.options:
                self._option(option, f"scope {scope.id}", f"Scope {scope.name}", [scope] if scope.active else [],
                             f"-ScopeId {quote(scope.id)}")
            for name, options in scope.reservations:
                for option in options:
                    self._option(option, f"scope {scope.id} {name}", f"Reservation {name} in {scope.name}", [scope], "")

    def _option(self, option: readers.Option, key: str, place: str, using: list[readers.Scope], target: str) -> None:
        text = ", ".join(option.values)
        uses = self.out.names.uses(text)
        if not uses:
            return
        shown = OPTION.get(option.id, f"option {option.id}")
        others = any(not self.out.names.uses(v) for v in option.values)
        # A device that is off or away learns of the change only when its lease ends, so the full lease counts.
        longest = max(using, key=lambda s: s.lease, default=None)
        who = " and ".join(s.name for s in using)
        if not using:
            level, breaks = "cleanup", "Nothing stops. No active scope takes this value."
        elif others:
            level, breaks = "weaker", f"{who}: works on through the other server in the list, with a delay."
        elif option.id == "6":
            level, breaks = "stops", f"{who}: no name is found any more, so nearly everything looks down."
        else:
            level, breaks = "stops", f"{who}: the {shown} setting leads nowhere."
        endless = bool(longest) and longest.lease >= NEVER and level == "stops"
        if endless:
            breaks += f" A lease in {longest.name} never ends, so no device there asks again by itself."
        # The role moves first, so from then on the new server holds these options.
        host = f"-ComputerName {quote(self.new_server.name)} " if "DHCP" in self.parsed.get("roles", {}) else ""
        target = (host + target).strip()
        by_id = f"-OptionId {option.id} -Value" if option.id != "6" else "-DnsServer"

        def command(values: list[str]) -> str:
            return f"Set-DhcpServerv4OptionValue {target} {by_id} ".replace("  ", " ") + ",".join(map(quote, values))

        reservation = place.startswith("Reservation")
        self.reference(Finding(
            f"dhcp:{key}:{option.id}", "dhcp", f"{place}, {shown}", text, "", breaks, level,
            0 if endless or not longest else min(longest.lease, NEVER),
            f"a device keeps the old value until its lease ends, up to {span(longest.lease)} in {longest.name}"
            if longest and not endless else "", by_hand=endless,
            change=("Change the option of this reservation in the DHCP console." if reservation
                    else command([self.new(v) for v in option.values]))
            + ("\n# Then on each device, or restart it\nipconfig /renew" if endless else ""),
            check=f"Get-DhcpServerv4OptionValue {target} -OptionId {option.id}".replace("  ", " "),
            undo="Set the old value again in the DHCP console." if reservation else command(list(option.values)),
        ))

    def gpo(self, settings: list[readers.Setting]) -> None:
        for s in settings:
            uses = self.out.names.uses(s.value)
            if not uses:
                continue
            words = f"{s.area} {s.label} {s.value}".lower()
            if "drive" in words:
                breaks = f"Drive {s.label} does not connect."
            elif "print" in words:
                breaks = f"The printer {s.label} is gone."
            elif "update" in words or ":8530" in words or ":8531" in words:
                breaks = "PCs stop getting Windows updates, and nobody sees an error."
            elif "script" in words:
                breaks = "The script does not run."
            else:
                breaks = "The setting leads to a server that is gone."
            backup = f"Backup-GPO -Name {quote(s.policy)} -Path 'C:\\Move\\gpo'"
            self.reference(Finding(
                f"gpo:{s.policy}:{s.area}:{s.label}", "gpo", f"{s.policy}, {s.label.rstrip(':')}", s.value, "",
                breaks if s.linked else "Nothing stops. The policy is not linked anywhere, so it reaches nobody.",
                "stops" if s.linked else "cleanup",
                (DAY if s.user else 2 * HOUR) if s.linked else 0,
                ("people get it at their next sign-in, counted here as one day" if s.user
                 else "PCs read policies again every 90 to 120 minutes") if s.linked else "",
                change=f"{backup}\n# Then edit the policy in the Group Policy console: "
                       f"{quote(s.value)} becomes {quote(self.new(s.value))}",
                check="gpresult /h C:\\Move\\result.html" if s.user else "gpresult /scope computer /r",
                undo=f"Restore-GPO -Name {quote(s.policy)} -Path 'C:\\Move\\gpo'",
            ))

    def firewall(self, conf: readers.Firewall) -> None:
        clients = {c.address for c in self.parsed.get("nps", [])}
        own = next(iter(sorted(conf.own & clients)), "")
        together: dict[str, list[readers.Line]] = {}
        for line in conf.lines:
            together.setdefault(line.path, []).append(line)
        for line in conf.lines:
            if not self.out.names.uses(line.value):
                continue
            top = line.parts[0] if line.parts else ""
            key, level, wait, why = f"firewall:{line.path}:{line.key}", "stops", 0, ""
            breaks = "The firewall setting leads to a server that is gone."
            if "relay" in line.key:
                breaks = f"Devices behind {line.parts[-1]} get no address, because their requests go to the old server."
            elif top == "user radius":
                breaks = "VPN sign-in fails."
                key = f"radius:{own}" if own else key
            elif top == "firewall address":
                breaks = "Rules that use this address object do not let traffic to the new server through."
            elif "dns" in line.key or top == "system dns":
                near = [x for x in together[line.path] if x.key != line.key
                        and re.search(r"dns|primary|secondary", x.key)]
                spare = any(not self.out.names.uses(x.value) for x in near)
                level = "weaker" if spare else "stops"
                breaks = "Name lookup falls back to the second server." if spare else "Name lookup fails here."
                if top.startswith("vpn"):
                    wait, why = 8 * HOUR, "connected VPN users keep the old value until they reconnect, counted as 8 hours"
            nest = [f'edit "{p}"' if e else f"config {p}" for p, e in zip(line.parts, line.edits, strict=True)]
            close = ["end"] * line.edits.count(False)
            self.reference(Finding(
                key, "firewall", f"{line.path}, {line.key}", line.value, "", breaks, level, wait, why,
                change="\n".join([*nest, f"set {line.key} {self.new(line.value)}", *close]),
                check="Read the configuration again and load it here as a later file.",
                undo="\n".join([*nest, f"set {line.key} {line.value}", *close])))

    def devices(self, devices: list[readers.Device]) -> None:
        by_hand = "Change it on the device itself. It has a fixed address, so no server setting reaches it."
        for d in devices:
            dns = [v for k, v in d.cells.items() if k.startswith("dns") and v]
            hit = [v for v in dns if self.out.names.uses(v)]
            again = "Read the setting back from the device."
            if hit:
                spare = len(hit) < len(dns)
                self.reference(Finding(
                    f"device:{d.name}:dns", "devices", f"{d.name}, DNS set by hand", ", ".join(dns), "",
                    f"{d.name} loses its spare DNS server." if spare else f"{d.name} finds no names any more.",
                    "weaker" if spare else "stops", by_hand=True, change=by_hand, check=again,
                    undo=f"Set {', '.join(dns)} again."))
            for column, value in d.cells.items():
                if column in ("name", "ip") or column.startswith("dns"):
                    continue
                radius = column == "radius"
                self.reference(Finding(
                    f"radius:{d.ip}" if radius else f"device:{d.name}:{column}", "devices", f"{d.name}, {column}", value,
                    "", f"Nobody can sign in through {d.name}." if radius else f"{d.name} cannot reach the server.",
                    by_hand=True, change=by_hand, check=again, undo=f"Set {value} again."))

    def nps(self, clients: list[readers.Client]) -> None:
        settled = {d.ip for d in self.parsed.get("devices", []) if d.cells.get("radius")}
        fire: readers.Firewall | None = self.parsed.get("firewall")
        if fire and any(x.parts[:1] == ("user radius",) and x.key == "server" for x in fire.lines):
            settled |= fire.own
        for c in clients:
            if c.address in settled or f"radius:{c.address}" in self.out.findings:
                continue
            self.add(Finding(
                f"radius:{c.address}", "nps", f"{c.name}, RADIUS client", c.address, "address",
                f"Nobody can sign in through {c.name}. It is set up as a client of this server, "
                "but no other file says where it sends sign-ins.", by_hand=True,
                change=f"Look at the device, and set its RADIUS server to {self.new_server.ip}.",
                check="Read the setting back from the device, and add the device to the device list.",
                undo=f"Set {self.old.ip} again."))


def span(seconds: int) -> str:
    for size, word in ((DAY, "day"), (HOUR, "hour"), (60, "minute")):
        if seconds >= size and seconds % size == 0:
            n = seconds // size
            return f"{n} {word}{'' if n == 1 else 's'}"
    return f"{seconds} second{'' if seconds == 1 else 's'}" if seconds < 120 else f"{round(seconds / 60)} minutes"
