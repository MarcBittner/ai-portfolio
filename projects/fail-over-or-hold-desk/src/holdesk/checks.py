"""What stops a service on the standby site, how many users fit there, and what each fix changes."""

import ipaddress
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import combinations
from math import ceil, floor

from .conf import Conf, Entry, Obj, entry_value, full_name, short_name
from .models import FIX_MINUTES, Service

PORTS_PER_ADDRESS = 64_512  # source ports 1024 to 65535, reusable for each destination server
CAPACITY_FIXES = {"members", "lease", "snat", "vip_limit", "max_users"}
OWNERS = {
    "lease": "Network Engineering", "snat": "Network Engineering", "cert": "Certificate owner",
    "waf": "Security Architecture",
}
UNLIMITED = 10**9


@dataclass
class Fix:
    id: str
    kind: str
    title: str
    command: str
    minutes: int
    required: bool
    virtual: str
    owner: str
    data: dict = field(default_factory=dict)


@dataclass
class Finding:
    kind: str
    title: str
    detail: str
    stops: bool
    east: dict | None = None
    west: dict | None = None


@dataclass
class Limit:
    kind: str
    label: str
    users: int
    detail: str


@dataclass
class Member:
    name: str
    state: str
    limit: int
    entry: Entry


@dataclass
class Check:
    findings: list[Finding]
    limits: list[Limit]
    room: int
    fixes: list[Fix]
    unfixable: list[str]


@dataclass
class Side:
    """One virtual server and everything it leans on, at one site."""

    conf: Conf
    virtual: Obj

    def __post_init__(self):
        self.parts = self.conf.reachable(self.virtual)
        self.pool_name = self.virtual.value("pool")
        self.pool = self.conf.get("ltm pool", self.pool_name)
        self.members = [self._member(e) for e in (self.pool.block("members") if self.pool else None) or []]
        self.up = [m for m in self.members if m.state == "up"]
        self.leases = self.kind("apm resource leasepool")
        self.policies = self.kind("asm policy")
        rules = self.virtual.block("rules") or []
        self.rules = [full_name(w) for e in rules for w in e.head.split()]
        translation = self.virtual.block("source-address-translation") or []
        self.snat_type = entry_value(translation, "type")
        self.snat = self.conf.get("ltm snatpool", entry_value(translation, "pool"))

    def kind(self, kind: str) -> list[Obj]:
        return [o for o in self.parts if o.kind == kind]

    @staticmethod
    def _member(e: Entry) -> Member:
        session, state = entry_value(e.body or [], "session"), entry_value(e.body or [], "state")
        now = "up"
        if session == "user-disabled" or state == "user-down":
            now = "drained"
        elif state and state.endswith("down"):
            now = "down"
        return Member(short_name(e.head), now, _number(entry_value(e.body or [], "connection-limit")), e)

    def snat_addresses(self) -> list[str]:
        return [short_name(w) for e in (self.snat.block("members") if self.snat else None) or [] for w in e.head.split()]

    def snat_count(self) -> int:
        if self.snat_type == "snat" or self.snat:
            return len(self.snat_addresses())
        return 1 if self.snat_type == "automap" else 0

    def certs(self) -> list[tuple[str, Obj | None, int | None]]:
        """Name, object and expiry of each certificate this virtual server shows to clients."""
        out = []
        for profile in self.kind("ltm profile client-ssl"):
            names = {e.head.split()[1] for top in profile.body for e in top.walk() if e.head.startswith("cert ")}
            for name in sorted(names - {"none"}):
                obj = self.conf.get("sys file ssl-cert", name)
                expiry = _number(obj.value("expiration-date")) if obj else 0
                out.append((full_name(name), obj, expiry or None))
        return out

    def waf(self) -> str:
        """none, blocking, watching or unknown."""
        attached = [
            w for o in self.kind("ltm policy") for top in o.body for e in top.walk()
            if e.body is not None and any(c.head == "asm" for c in e.body)
            for w in [entry_value(e.body, "policy")] if w
        ]
        if not attached and not self.policies:
            return "none"
        modes = {o.value("blocking-mode") for o in self.policies} | (set() if self.policies else {None})
        if "disabled" in modes:
            return "watching"
        return "unknown" if None in modes else "blocking"


def _number(value: str | None) -> int:
    return int(value) if value and value.isdigit() else 0


def side(conf: Conf, virtual: str) -> Side | None:
    obj = conf.get("ltm virtual", virtual)
    return Side(conf, obj) if obj else None


def _show(obj: Obj | None, entry: Entry | None = None, lines: int = 9) -> dict | None:
    if obj is None:
        return None
    if entry is None:
        text, line = obj.text, obj.line
    else:
        begin = obj.text.rfind("\n", 0, entry.start) + 1
        text, line = obj.text[begin : entry.end], entry.line
    rows = text.split("\n")
    if len(rows) > lines:
        rows = rows[:lines] + ["    ..."]
    return {"object": f"{obj.kind} {short_name(obj.name)}", "line": line, "text": "\n".join(rows)}


def _lease_range(word: str) -> tuple[int, int] | None:
    try:
        first, _, last = short_name(word).partition("-")
        a = int(ipaddress.IPv4Address(first))
        return a, int(ipaddress.IPv4Address(last)) if last else a
    except ValueError:
        return None


def _lease_ranges(side_: Side) -> list[tuple[int, int]]:
    words = [e.head.split()[0] for o in side_.leases for e in o.block("members") or []]
    return [r for r in map(_lease_range, words) if r and r[1] >= r[0]]


def limits(service: Service, s: Side) -> list[Limit]:
    out = []
    conns, up = service.conns_per_user, len(s.up)
    if s.members and service.sessions_per_server:
        out.append(Limit("servers", "Servers in the pool", up * service.sessions_per_server,
                         f"{up} of {len(s.members)} servers usable x {service.sessions_per_server:,} sessions each"))
    if s.up and all(m.limit for m in s.up):
        total = sum(m.limit for m in s.up)
        out.append(Limit("member_limit", "Connection limit on the servers", floor(total / conns),
                         f"{total:,} connections allowed / {conns:g} per user"))
    if s.leases:
        ranges = _lease_ranges(s)
        count = sum(b - a + 1 for a, b in ranges)
        out.append(Limit("lease", "Addresses in the lease pool", count, f"{count:,} addresses, one for each tunnel"))
    if service.licence is not None:
        out.append(Limit("licence", "Licensed concurrent users", service.licence,
                         f"{service.licence:,} concurrent users licensed at this site"))
    top = [n for o in s.kind("apm profile access") if (n := _number(o.value("max-concurrent-users")))]
    if top:
        out.append(Limit("max_users", "User limit in the access profile", min(top), "max-concurrent-users"))
    if vip := _number(s.virtual.value("connection-limit")):
        out.append(Limit("vip_limit", "Connection limit on the virtual server", floor(vip / conns),
                         f"{vip:,} connections allowed / {conns:g} per user"))
    if s.snat_count() and s.members:
        users = floor(s.snat_count() * PORTS_PER_ADDRESS * up / conns)
        plural = "address" if s.snat_count() == 1 else "addresses"
        out.append(Limit("snat", "Source ports for address translation", users,
                         f"{s.snat_count()} {plural} x {PORTS_PER_ADDRESS:,} ports x {up} servers"
                         f" / {conns:g} connections per user"))
    return sorted(out, key=lambda x: x.users)


def room(service: Service, s: Side) -> int:
    found = limits(service, s)
    return max(0, (found[0].users if found else UNLIMITED) - service.west_users)


def _day(epoch: int) -> str:
    try:
        return datetime.fromtimestamp(epoch, UTC).strftime("%d %B %Y %H:%M UTC").lstrip("0")
    except (OverflowError, ValueError, OSError):
        return "a date that cannot be read"


def check(
    service: Service, east_conf: Conf, west_conf: Conf, now: datetime, repair: int, fix_minutes: dict[str, int],
    names: tuple[str, str] = ("East", "West"),
) -> Check:
    en, wn = names
    east = side(east_conf, service.virtual)
    if east is None:
        raise ValueError(f"{service.label}: virtual server {service.virtual} is not in the {en} configuration")
    west = side(west_conf, service.virtual)
    if west is None:
        title = f"No virtual server {short_name(service.virtual)} at {wn}"
        gone = Finding("virtual_missing", title, "Building one is a planned change, not an incident step.", True,
                       _show(east.virtual, lines=6))
        return Check([gone], [], 0, [], [title])

    minutes = FIX_MINUTES | fix_minutes
    findings: list[Finding] = []
    fixes: list[Fix] = []
    unfixable: list[str] = []

    def fix(kind: str, title: str, command: str, required: bool, part: str = "", **data):
        fixes.append(Fix(f"{service.id}:{kind}{part}", kind, title, command, minutes[kind], required,
                         service.virtual, OWNERS.get(kind, "Infrastructure Operations"), data))

    def stop(kind: str, title: str, detail: str, e=None, w=None, fixable=True):
        findings.append(Finding(kind, title, detail, True, e, w))
        if not fixable:
            unfixable.append(title)

    vs = short_name(west.virtual.name)
    if west.virtual.flag("disabled"):
        stop("virtual_disabled", f"Virtual server is disabled at {wn}", "It answers nobody until it is enabled.",
             None, _show(west.virtual, west.virtual.find("disabled")))
        fix("virtual_disabled", f"Enable {vs}", f"tmsh modify ltm virtual {vs} enabled", True)

    if east.pool_name and not west.pool:
        stop("pool_missing", f"No server pool behind {vs} at {wn}", "There is nothing to send users to.",
             _show(east.virtual, east.virtual.find("pool")), _show(west.virtual, lines=6), fixable=False)
    drained = [m for m in west.members if m.state == "drained"]
    down = [m for m in west.members if m.state == "down"]
    if west.pool and not west.up:
        stop("members", "No usable server in the pool", f"{len(drained)} drained, {len(down)} down.", None,
             _show(west.pool), fixable=bool(drained))

    _check_certs(service, east, west, now, repair, names, stop, fix, findings)
    _check_waf(service, east, west, repair, names, stop, fix, findings)

    for name in east.rules:
        rule, theirs = east_conf.get("ltm rule", name), west_conf.get("ltm rule", name)
        if name not in west.rules:
            attached = [*west.rules, name]
            stop("irule", f"iRule {short_name(name)} is not attached at {wn}",
                 "Traffic would be handled differently after the move.", _show(rule) or _show(east.virtual),
                 _show(west.virtual, west.virtual.find("rules")), fixable=bool(rule))
            if rule:
                fix("irule", f"Copy iRule {short_name(name)} and attach it",
                    f"tmsh load sys config merge file /var/tmp/{short_name(name).replace('/', '_')}.conf\n"
                    f"tmsh modify ltm virtual {vs} rules {{ {' '.join(attached)} }}", True, f":{short_name(name)}",
                    rule=name)
        elif rule and theirs and rule.text.split() != theirs.text.split():
            findings.append(Finding("irule_differs", f"iRule {short_name(name)} differs between the sites",
                                    "The move is allowed. Read both before the cutover.", False, _show(rule, lines=14),
                                    _show(theirs, lines=14)))

    found = limits(service, west)
    space = room(service, west)
    if down:
        findings.append(Finding("down", f"{len(down)} of {len(west.members)} servers marked down by the monitor",
                                "Not counted as room, and not something a command can bring back.", False, None,
                                _show(west.pool, down[0].entry)))
    if not found:
        findings.append(Finding("no_limit", "No capacity limit known",
                                "Nothing in the configuration or the inputs says how many users fit.", False))
    _offer_capacity(service, east, west, west_conf, drained, space, fix)
    if not unfixable:
        fixes = _useful(fixes, service, east_conf, west_conf)
    if drained and west.up:
        why = entry_value(drained[0].entry.body or [], "description")
        findings.append(Finding("drained", f"{len(drained)} of {len(west.members)} servers taken out of service",
                                f"Note in the configuration: {why}" if why else "No reason is noted.", False, None,
                                _show(west.pool, drained[0].entry)))
    if found and space < service.east_users:
        findings.append(Finding("room", f"Room for {space:,} of {service.east_users:,} users",
                                f"First limit reached: {found[0].label.lower()}, {found[0].detail}.", False,
                                *_limit_lines(found[0].kind, east, west)))
    return Check(findings, found, space, fixes, unfixable)


def _limit_lines(kind: str, east: Side, west: Side) -> tuple[dict | None, dict | None]:
    pick = {"lease": lambda s: s.leases[0] if s.leases else None, "snat": lambda s: s.snat or s.virtual,
            "vip_limit": lambda s: s.virtual, "member_limit": lambda s: s.pool, "servers": lambda s: s.pool}
    get = pick.get(kind)
    return (_show(get(east)), _show(get(west))) if get else (None, None)


def _check_certs(service, east, west, now, repair, names, stop, fix, findings):
    en, wn = names
    at = int((now if now.tzinfo else now.replace(tzinfo=UTC)).timestamp())
    good = [c for c in east.certs() if c[2] and c[2] > at + repair * 60]
    for name, obj, expiry in west.certs():
        same = next((c for c in good if c[0] == name), good[0] if len(good) == 1 else None)
        if expiry is None:
            findings.append(Finding("cert_unknown", f"Expiry of {short_name(name)} is not in the {wn} text",
                                    "Add the output of: tmsh list sys file ssl-cert", False))
        elif expiry <= at + repair * 60:
            word = "expired" if expiry <= at else "expires during the repair"
            stop("cert", f"Certificate {word} at {wn}",
                 f"{short_name(name)} has the end date {_day(expiry)}. After that every client is refused.",
                 _show(same[1]) if same else None, _show(obj), fixable=bool(same))
            if same:
                file = short_name(name).replace("/", "_").removesuffix(".crt")
                fix("cert", f"Copy the valid certificate and key from {en}",
                    f"tmsh modify sys file ssl-cert {short_name(name)} source-path file:/var/tmp/{file}.crt\n"
                    f"tmsh modify sys file ssl-key {file}.key source-path file:/var/tmp/{file}.key", True,
                    f":{short_name(name)}" if len(west.certs()) > 1 else "", west=name, east=same[0])


def _check_waf(service, east, west, repair, names, stop, fix, findings):
    en, wn = names
    here, there = east.waf(), west.waf()
    if here in ("none", "watching"):
        if here == "watching" and there != "blocking":
            findings.append(Finding("waf_same", "The WAF policy does not block at either site",
                                    f"Moving adds no exposure that {en} does not have today.", False))
        return
    if there == "blocking":
        return
    said = {
        "none": (f"No WAF policy on the {wn} virtual server", "The service would face the internet unprotected."),
        "watching": (f"WAF policy only watches at {wn}", "Blocking mode is off, so attacks are logged and let in."),
        "unknown": (f"Cannot tell whether the {wn} WAF policy blocks",
                    "Its asm policy object or blocking-mode line is missing. Add: tmsh list asm policy"),
    }[there]
    policy = west.policies[0] if west.policies else None
    e, w = _show(east.policies[0] if east.policies else east.virtual), _show(policy or west.virtual)
    accepted = service.waf_exception
    if accepted and accepted.minutes >= repair:
        findings.append(Finding("waf_accepted", said[0], f"Accepted by {accepted.by} for {accepted.minutes} minutes.",
                                False, e, w))
        return
    note = said[1]
    if accepted:
        note += f" The exception by {accepted.by} ends after {accepted.minutes} minutes, before the repair does."
    source = east.policies[0] if east.policies else None
    target = policy or source
    stop("waf", said[0], note, e, w, fixable=bool(target))
    if target:
        name = short_name(target.name)
        first = f"tmsh load sys config merge file /var/tmp/{name}.conf\n" if there == "none" else ""
        fix("waf", "Turn on blocking in the WAF policy" if there != "none" else f"Copy the WAF policy from {en}",
            f"{first}tmsh modify asm policy {name} blocking-mode enabled\ntmsh publish asm policy {name}", True)


def _offer_capacity(service: Service, east: Side, west: Side, conf: Conf, drained, space, fix):
    users = service.east_users + service.west_users
    if drained and (space < service.east_users or not west.up):
        rows = " ".join(f"{m.name} {{ session user-enabled state user-up }}" for m in drained)
        fix("members", f"Put {len(drained)} drained server{'s' if len(drained) > 1 else ''} back into the pool",
            f"tmsh modify ltm pool {short_name(west.pool.name)} members modify {{ {rows} }}", not west.up)
    if space >= service.east_users:
        return
    fixed = [users]
    if service.licence is not None:
        fixed.append(service.licence)
    if west.members and service.sessions_per_server:
        fixed.append((len(west.up) + len(drained)) * service.sessions_per_server)
    target = min(fixed)
    vs = short_name(west.virtual.name)

    ranges = _lease_ranges(west)
    short = target - sum(b - a + 1 for a, b in ranges)
    if ranges and short > 0:
        blocks = ceil((short + 2) / 256)
        first = (max(b for _, b in ranges) // 256 + 1) * 256
        if first + blocks * 256 < 2**32:
            words = (ipaddress.IPv4Address(first + 1), ipaddress.IPv4Address(first + blocks * 256 - 2))
            span = f"{words[0]}-{words[1]}"
            name = short_name(west.leases[0].name)
            fix("lease", f"Add {blocks * 256 - 2:,} addresses to {name}, once the range is confirmed free and routed",
                f"tmsh modify apm resource leasepool {name} members add {{ {span} {{ }} }}", False, range=span)

    have = west.snat_addresses()
    per = PORTS_PER_ADDRESS * len(west.up)
    lacking = ceil(target * service.conns_per_user / per) - len(have) if west.snat and per else 0
    if 0 < lacking <= 64 and have:
        taken = conf.addresses | set(have)
        new, at = [], ipaddress.ip_address(have[-1].split("%")[0]) if _is_v4(have[-1]) else None
        while at is not None and len(new) < lacking and int(at) < 2**32 - 1:
            at += 1
            if str(at) not in taken and int(at) % 256 not in (0, 255):
                new.append(str(at))
        if len(new) == lacking:
            name = short_name(west.snat.name)
            fix("snat", f"Add {lacking} source address{'es' if lacking > 1 else ''} to {name}, once confirmed free",
                f"tmsh modify ltm snatpool {name} members add {{ {' '.join(new)} }}", False, addresses=new)

    mine, theirs = _number(west.virtual.value("connection-limit")), _number(east.virtual.value("connection-limit"))
    if mine and (theirs == 0 or theirs > mine):
        fix("vip_limit", f"Raise the connection limit on {vs} to the primary's",
            f"tmsh modify ltm virtual {vs} connection-limit {theirs}", False, value=theirs)
    for o in west.kind("apm profile access"):
        twin = east.conf.get(o.kind, o.name)
        mine = _number(o.value("max-concurrent-users"))
        theirs = _number(twin.value("max-concurrent-users")) if twin else mine
        if mine and (theirs == 0 or theirs > mine):
            name = short_name(o.name)
            fix("max_users", "Raise the user limit in the access profile to the primary's",
                f"tmsh modify apm profile access {name} max-concurrent-users {theirs}", False, profile=o.name,
                value=theirs)
            break


def _is_v4(word: str) -> bool:
    return bool(re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}(%\d+)?", word)) and all(
        int(x) < 256 for x in word.split("%")[0].split(".")
    )


def _apply_all(east: Conf, west: Conf, fixes) -> Conf:
    for f in fixes:
        west = apply_fix(east, west, f)[0]
    return west


def _useful(fixes: list[Fix], service: Service, east: Conf, west: Conf) -> list[Fix]:
    """Drops capacity work that adds no room once everything else is done."""
    kept = list(fixes)
    for f in [f for f in fixes if not f.required]:
        others = [x for x in kept if x is not f]
        with_it = room(service, side(_apply_all(east, west, kept), service.virtual))
        without = room(service, side(_apply_all(east, west, others), service.virtual))
        if without >= min(with_it, service.east_users):
            kept = others
    return kept


def options(service: Service, result: Check, east: Conf, west: Conf) -> list[tuple[list[Fix], int, Limit | None]]:
    """Every sensible set of fixes, with the room it leaves and the limit reached first."""
    if result.unfixable:
        return []
    must = [f for f in result.fixes if f.required]
    may = [f for f in result.fixes if not f.required]
    base = _apply_all(east, west, must)
    out: list[tuple[list[Fix], int, Limit | None]] = []
    for size in range(len(may) + 1):
        for extra in combinations(may, size):
            s = side(_apply_all(east, base, extra), service.virtual)
            space = room(service, s)
            if space > 0 and not any(space <= r and set(map(id, fs)) <= {*map(id, must), *map(id, extra)}
                                     for fs, r, _ in out):
                out.append(([*must, *extra], space, next(iter(limits(service, s)), None)))
    return out


def apply_fix(east: Conf, west: Conf, fix: Fix) -> tuple[Conf, int]:
    """The standby configuration as it reads once the fix is done, and the line where it changed."""
    vs = west.get("ltm virtual", fix.virtual)
    s, obj = Side(west, vs), vs
    if fix.kind == "virtual_disabled":
        e = next(e for e in vs.body if e.head == "disabled")
        obj = vs.cut(e.start, e.end, "enabled")
    elif fix.kind == "members":
        parts, at = [], 0
        for m in s.members:
            if m.state == "drained":
                text = s.pool.text[m.entry.start : m.entry.end]
                text = text.replace("session user-disabled", "session user-enabled").replace("user-down", "user-up")
                parts += [s.pool.text[at : m.entry.start], text]
                at = m.entry.end
        obj = s.pool.cut(0, at, "".join(parts))
    elif fix.kind == "lease":
        obj = s.leases[0].add_line("members", f"{fix.data['range']} {{ }}")
    elif fix.kind == "snat":
        obj = s.snat
        for a in fix.data["addresses"]:
            obj = obj.add_line("members", full_name(a))
    elif fix.kind in ("vip_limit", "max_users"):
        obj = vs if fix.kind == "vip_limit" else west.get("apm profile access", fix.data["profile"])
        key = "connection-limit" if fix.kind == "vip_limit" else "max-concurrent-users"
        e = obj.find(key)
        obj = obj.cut(e.start, e.end, f"{key} {fix.data['value']}")
    elif fix.kind == "cert":
        obj = west.get("sys file ssl-cert", fix.data["west"])
        source = east.get("sys file ssl-cert", fix.data["east"])
        obj = obj.cut(obj.text.index("{"), len(obj.text), source.text[source.text.index("{") :])
    elif fix.kind == "irule":
        name = fix.data["rule"]
        if not west.get("ltm rule", name):
            west = west.add(east.get("ltm rule", name))
        obj = vs.add_line("rules", name)
    elif fix.kind == "waf":
        obj, west = _patch_waf(east, west, s)
    if obj.added:
        return west.add(obj), obj.line
    return west.put(obj), obj.line


def _patch_waf(east: Conf, west: Conf, s: Side) -> tuple[Obj, Conf]:
    primary = Side(east, east.get("ltm virtual", s.virtual.name))
    if s.policies:
        for p in s.policies:
            mode = p.find("blocking-mode")
            at = p.text.index("{") + 1
            p = (p.cut(mode.start, mode.end, "blocking-mode enabled") if mode
                 else p.cut(at, at, "\n    blocking-mode enabled"))
            west = west.add(p) if p.added else west.put(p)
        return west.get("asm policy", s.policies[0].name), west
    for o in primary.policies:
        west = west.add(o)
    if s.waf() == "unknown":
        # The policy is attached here, but its own object was not in the pasted text.
        return s.virtual, west
    vs = s.virtual
    for o in primary.kind("ltm policy"):
        if any(p.kind == "asm policy" for p in east.reachable(o)):
            west = west.add(o)
            if not any(e.head == o.name for e in vs.block("policies") or []):
                vs = vs.add_line("policies", f"{o.name} {{ }}")
    return vs, west
