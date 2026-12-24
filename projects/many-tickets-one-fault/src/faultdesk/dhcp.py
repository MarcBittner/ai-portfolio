"""The DHCP server: scopes and leases as PowerShell exports them, and the two cmdlets that change them."""
import re
from dataclasses import dataclass, field, replace
from ipaddress import IPv4Address, IPv4Network

from .ios import MAX_LINES, Ref, Rejected, address


@dataclass(frozen=True)
class Scope:
    id: str
    network: IPv4Network
    name: str
    active: bool
    start: int
    end: int
    ref: Ref | None = field(default=None, compare=False)

    @property
    def size(self) -> int:
        return self.end - self.start + 1


@dataclass(frozen=True)
class Lease:
    ip: int
    scope: str
    mac: str
    host: str
    current: bool
    ref: Ref | None = field(default=None, compare=False)


def mac_of(text: str) -> str | None:
    m = re.sub(r"[-:.\s]", "", text).lower()
    return m if re.fullmatch(r"[0-9a-f]{12}", m) else None


def arguments(words: list[str]) -> dict[str, str]:
    out = {}
    while words:
        key = words.pop(0)
        if not key.startswith("-") or not words:
            raise Rejected(f"“{key}” is not a parameter with a value.")
        out[key[1:].lower()] = words.pop(0).strip("\"'")
    return out


def run(net, line: str) -> str:
    """Runs one cmdlet on the copy. Returns a note, or an empty string."""
    cmdlet, *words = line.split()
    name = cmdlet.lower()
    if name not in ("set-dhcpserverv4scope", "remove-dhcpserverv4lease"):
        raise Rejected("Only Set-DhcpServerv4Scope and Remove-DhcpServerv4Lease are tested here.")
    a = arguments(words)
    known = {"scopeid", "startrange", "endrange", "state"} if name.startswith("set") else {"scopeid", "clientid", "ipaddress"}
    if extra := set(a) - known:
        raise Rejected(f"The parameter -{min(extra)} is not read by this tool.")
    if "scopeid" not in a and "ipaddress" not in a:
        raise Rejected("-ScopeId is missing.")
    at = next((i for i, s in enumerate(net.scopes) if s.id == a.get("scopeid")), None)
    if "scopeid" in a and at is None:
        raise Rejected(f"There is no scope {a['scopeid']}.")
    if name.startswith("remove"):
        mac = mac_of(a.get("clientid", ""))
        ip = int(IPv4Address(address(a["ipaddress"]))) if "ipaddress" in a else None
        gone = [x for x in net.leases if (mac or ip) and x.mac == (mac or x.mac) and x.ip == (ip or x.ip)
                and x.scope == a.get("scopeid", x.scope)]
        if not gone:
            raise Rejected("No lease fits this. Give -ClientId or -IPAddress of an existing lease.")
        net.leases = [x for x in net.leases if x not in gone]
        return ""
    s = net.scopes[at]
    if ("startrange" in a) != ("endrange" in a):
        raise Rejected("Give -StartRange and -EndRange together.")
    if "startrange" in a:
        start, end = (int(IPv4Address(address(a[k]))) for k in ("startrange", "endrange"))
        inside = int(s.network.network_address) < start <= end < int(s.network.broadcast_address)
        if not inside:
            raise Rejected(f"The range has to lie inside {s.network}.")
        s = replace(s, start=start, end=end)
    if "state" in a:
        if a["state"].lower() not in ("active", "inactive"):
            raise Rejected("-State is Active or InActive.")
        s = replace(s, active=a["state"].lower() == "active")
    net.scopes = [*net.scopes[:at], s, *net.scopes[at + 1:]]
    cut = sum(x.scope == s.id and x.current and not s.start <= x.ip <= s.end for x in net.leases)
    return f"{cut} current leases lie outside the new range." if cut else ""


def apply(net, text: str) -> list[dict]:
    out = []
    lines = [x.strip() for x in text.splitlines() if x.strip()]
    if len(lines) > MAX_LINES:
        return [{"text": lines[0], "level": "error", "message": f"A change can hold {MAX_LINES} lines at most."}]
    for line in lines:
        if line.startswith("#"):
            continue
        try:
            note = run(net, line)
            out.append({"text": line, "level": "warning" if note else "ok", "message": note})
        except Rejected as e:
            out.append({"text": line, "level": "error", "message": str(e)})
    return out


def undo(old, new) -> list[str]:
    out = []
    for was, now in zip(old.scopes, new.scopes):
        if was != now:
            out.append(f"Set-DhcpServerv4Scope -ScopeId {was.id} -StartRange {IPv4Address(was.start)} "
                       f"-EndRange {IPv4Address(was.end)}" + ("" if was.active == now.active else
                                                              f" -State {'Active' if was.active else 'InActive'}"))
    return out
