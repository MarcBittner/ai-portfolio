"""Asks, for every path the team wrote down, what it does today and what it does after the plan."""

import re
import time
from dataclasses import dataclass, field

from .network import Estate, Hop, Leg, Subnet, first, inside, low, many, policy_text, prefixes
from .plan import Plan, PlanError, apply_changes, ip, net

MAX_PATHS = 60
MAX_ADDRESSES = 48
SCAN_PORTS = (22, 443, 1433, 3389)
MAX_SCAN_SUBNETS = 24
MAX_SCAN_SECONDS = 3

GOOD = ("works", "shut")


@dataclass
class Sample:
    """One pair of addresses tried."""

    subnet: Subnet
    src: object
    dst: object
    open: bool | None
    request: Leg
    reply: Leg | None = None


@dataclass
class Answer:
    state: str  # open, closed, partly, unknown, absent
    samples: list[Sample] = field(default_factory=list)
    name: Leg | None = None
    text: str = ""
    tried: int = 0

    def worst(self, want) -> Sample | None:
        order = (False, None, True) if want == "open" else (True, None, False)
        return next((s for o in order for s in self.samples if s.open is o), None)


def clean_paths(raw) -> list[dict]:
    if not isinstance(raw, list):
        raise PlanError("The list of paths must be a JSON list.")
    if len(raw) > MAX_PATHS:
        raise PlanError(f"At most {MAX_PATHS} paths can be checked at once.")
    out, seen = [], set()
    for i, p in enumerate(raw, 1):
        if not isinstance(p, dict):
            raise PlanError(f"Path {i} is not an object.")
        sources = [str(x).strip()[:300] for x in many(p.get("from")) if str(x).strip()]
        to, name = str(p.get("to") or "").strip()[:300], str(p.get("name") or "").strip()[:120]
        if not sources or not to:
            raise PlanError(f"Path {i} needs a start and an end.")
        if len(sources) > 8:
            raise PlanError(f"Path {i} has more than 8 starts.")
        port = p.get("port")
        if isinstance(port, str) and port.isdigit():
            port = int(port)
        if not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535:
            raise PlanError(f"Path {i} needs a port from 1 to 65535.")
        if p.get("want") not in ("open", "closed"):
            raise PlanError(f'Path {i} needs "want": "open" or "closed".')
        pid = str(p.get("id") or f"path-{i}")[:80]
        while pid in seen:
            pid += "-2"
        seen.add(pid)
        out.append(
            {
                "id": pid,
                "name": name or f"{sources[0]} to {to}"[:120],
                "from": sources,
                "to": to,
                "port": port,
                "want": p["want"],
                "new": p.get("new") is True and p["want"] == "open",
                "impact": str(p.get("impact") or "")[:200],
                "owner": str(p.get("owner") or "")[:60],
            }
        )
    return out


# ---------------------------------------------------------------- where a path starts and ends


def ends(e: Estate, what: str) -> tuple[list[Subnet], list, list[str]] | None:
    """(subnets, fixed addresses, security groups) of a resource, or None when it is not in this estate."""
    if what in e.subnets:
        return [e.subnets[what]], [], []
    r = e.res.get(what)
    if not r:
        return None
    v = r.values
    vpc = first(v.get("vpc_config"))
    ids = many(v.get("subnet_id")) + many(v.get("subnet_ids")) + many(v.get("subnets")) + many(vpc.get("subnet_ids"))
    groups = many(v.get("vpc_security_group_ids")) + many(vpc.get("security_group_ids"))
    if r.type in ("aws_lb", "aws_network_interface"):
        groups += many(v.get("security_groups"))
    fixed = [v.get("private_ip")]
    for c in many(v.get("ip_configuration")):
        if isinstance(c, dict):
            ids += many(c.get("subnet_id"))
            fixed.append(c.get("private_ip_address"))
    if r.type == "azurerm_private_endpoint":
        fixed = [a for a, pe, _ in e.endpoints if pe is r]
    if r.type in ("azurerm_linux_virtual_machine", "azurerm_windows_virtual_machine"):
        for nic in many(v.get("network_interface_ids")):
            n = e.by_id(nic, "azurerm_network_interface")
            if n:
                s, f, _ = ends(e, n.address) or ([], [], [])
                ids += [x.values.get("id") for x in s]
                fixed += f
    subnets = []
    for i in ids:
        s = e.subnet_ids.get(low(i))
        if s and s not in subnets:
            subnets.append(s)
    return subnets, [ip(a) for a in fixed if a and ip(a)], groups


def groups_at(e: Estate, n, a) -> list[str]:
    """The security groups of the machine that holds this address, if the plan names one."""
    for kind in ("aws_instance", "aws_network_interface"):
        for r in e.of(kind):
            if ip(r.values.get("private_ip") or "") == a:
                subnets, _, groups = ends(e, r.address)
                if subnets and subnets[0].net is n:
                    return groups
    return []


def breakpoints(e: Estate) -> list[int]:
    """Every address where some prefix in the estate begins or ends: between two of them all addresses behave alike."""
    if "breaks" in e._cache:
        return e._cache["breaks"]
    found = set()

    def scan(v):
        if isinstance(v, str):
            p = net(v) if len(v) <= 31 else None
            if p:
                found.update((int(p.network_address), int(p.broadcast_address) + 1))
            elif "-" in v and len(v) <= 31 and ip(v.split("-")[0]):
                lo, hi = (ip(x) for x in v.split("-", 1))
                if hi:
                    found.update((int(lo), int(hi) + 1))
        elif isinstance(v, (list, tuple)):
            for x in v:
                scan(x)
        elif isinstance(v, dict):
            for x in v.values():
                scan(x)

    for r in e.res.values():
        scan(r.values)
    e._cache["breaks"] = sorted(found)
    return e._cache["breaks"]


def representatives(cidrs, cuts) -> list:
    """One usable address for each group of addresses that every rule treats alike."""
    out = []
    for c in cidrs:
        lo, hi = int(c.network_address), int(c.broadcast_address)
        # Both clouds keep the first four addresses of a subnet and the last one.
        a, b = (lo + 4, hi - 1) if c.prefixlen < 30 else (lo, hi)
        edges = [a, *[x for x in cuts if a < x <= b]]
        out += [ip(str(net("0.0.0.0/0").network_address + x)) for x in edges]
    return out


# ---------------------------------------------------------------- one path in one estate


def ask(e: Estate, path: dict, cuts=None) -> Answer:
    gap = missing(e, path)
    if gap:
        return Answer("unknown", text=gap)
    starts = []
    for what in path["from"]:
        found = ends(e, what)
        if not found or not found[0]:
            continue
        subnets, fixed, groups = found
        for s in subnets:
            own = [a for a in fixed if inside(a, s.cidrs)]
            starts.append((s, own or representatives(s.cidrs, cuts or breakpoints(e)), groups))
    if not starts:
        return Answer("absent", text="The start of this path does not exist here.")

    samples, name_leg = [], None
    for s, addresses, groups in starts:
        targets, expected, dst_groups, leg = goal(e, path, s, cuts)
        name_leg = name_leg if name_leg and name_leg.state != "open" else leg or name_leg
        if not targets:
            state = None if leg and leg.state == "unknown" else False
            for a in addresses[:1]:
                samples.append(Sample(s, a, None, state, Leg(state="blocked")))
            continue
        if len(addresses) * len(targets) > MAX_ADDRESSES * 4:
            return Answer("unknown", text=f"{len(addresses)} by {len(targets)} groups of addresses are too many to try one by one. Name a smaller start or end.")
        for a in addresses:
            for b in targets:
                samples.append(connect(e, s, a, b, path["port"], groups, dst_groups, expected))
    answers = {x.open for x in samples}
    state = "open" if answers == {True} else "closed" if answers == {False} else "partly" if True in answers and False in answers else "unknown"
    if state == "unknown" and True in answers and path["want"] == "closed":
        state = "partly"
    if state == "unknown" and False in answers and path["want"] == "open":
        state = "partly" if True in answers else "closed"
    return Answer(state, samples, name_leg, tried=len(samples))


def is_host(to: str) -> bool:
    return bool(re.fullmatch(r"(?=.*[a-zA-Z])[\w-]+(\.[\w-]+)+", to)) and not re.match(r"(aws|azurerm|module)[_.]", to)


def missing(e: Estate, path) -> str:
    """Why a start or an end cannot be placed. Without this a spelling mistake would look like a closed path."""
    to = path["to"]
    for what in [*path["from"], *([] if ip(to) or net(to) or is_host(to) else [to])]:
        found = ends(e, what)
        if not found and what not in e.names:
            return f"{what} is not in this plan. Check the spelling."
        if found and not found[0]:
            return f"{what} has no subnet that this plan knows. Name a subnet or a machine."
    return ""


def goal(e: Estate, path, start: Subnet, cuts):
    """(addresses, networks they must be in, security groups, name lookup)"""
    to = path["to"]
    found = ends(e, to)
    if found:
        subnets, fixed, groups = found
        if to in e.assumed:
            leg = Leg()
            leg.note(f"{to} gets its address when the plan is applied. Tried here with {e.assumed[to]}", "azure", subnets[0].net.name)
            return fixed, [subnets[0].net], groups, leg
        return fixed or representatives([c for s in subnets for c in s.cidrs], cuts or breakpoints(e)), [s.net for s in subnets], groups, None
    a = ip(to)
    if a:
        return [a], None, None, None
    if net(to):
        return representatives([net(to)], cuts or breakpoints(e)), None, None, None
    if not is_host(to):
        return [], None, None, Leg().stop("absent", f"{to} does not exist here", "", "", state="blocked")
    if path["want"] == "closed":
        # Whoever is not meant to get in does not need the name, only the address.
        address = e.address_of(to)
        if address:
            leg = Leg()
            leg.note(f"{to} is {address}. A path that must stay closed is tried by address, whether or not the name can be looked up", "azure", "Names")
            return [ip(address)], None, None, leg
        return [], None, None, Leg().stop("dns_unknown", f"No private zone in this plan holds {to}", "", "", state="unknown")
    leg = e.resolve(start.net, to)
    return ([ip(leg.ctx["ip"])] if leg.state == "open" else []), None, None, leg


def connect(e: Estate, s: Subnet, a, b, port, groups, dst_groups, expected) -> Sample:
    if dst_groups is None:
        dst_groups = next((g for n in (expected or e.nets.values()) if inside(b, n.cidrs) for g in [groups_at(e, n, b)] if g), [])
    there = e.walk(s, a, b, port, groups=groups, dst_groups=dst_groups)
    if there.state != "open":
        return Sample(s, a, b, None if there.state == "unknown" else False, there)
    if expected and there.end.net not in expected:
        last = there.hops.pop()
        there.end = None
        there.stop("wrong_net", last.text + f", not in {expected[0].name}", last.cloud, last.at, _by(there), **_last(there))
        return Sample(s, a, b, False, there)
    endpoint = next((pe for x, pe, _ in e.endpoints if x and ip(x) == b), None)
    origin = there.end
    if endpoint and there.ctx.get("last"):
        # A private endpoint ignores the route table of its subnet: it answers to the router that asked, which then
        # routes the reply itself.
        origin = there.ctx["last"]
    if origin is s:
        back = Leg(end=s)
        back.note("The private endpoint answers inside the same network", "azure", there.end.net.name)
        return Sample(s, a, b, True, there, back)
    back = e.walk(origin, b, a, port, reply=True, guarded=there.firewalls)
    if endpoint:
        back.hops.insert(0, Hop(f"The private endpoint answers to {origin.name}, whatever its own route table says", "azure", there.end.net.name))
        back.firewalls += [f for f in there.firewalls if f not in back.firewalls and origin.role == "firewall"]
    if back.state == "open" and back.end is not s:
        last = back.hops.pop()
        back.end = None
        back.stop("wrong_net", last.text + f", not at the sender in {s.net.name}", last.cloud, last.at, _by(back), **_last(back))
    elif back.code == "no_host":
        back.hops[-1].text += f". The sender is in {s.net.name}" if back.ctx.get("wrong") is not s.net else ""
    missing = [f for f in there.firewalls if f not in back.firewalls]
    if back.state == "open" and missing:
        fw = e.res[missing[0]]
        back.stop("asymmetric_back", f"The reply goes around firewall {fw.values.get('name')}, which then drops the rest of the connection", "azure", fw.values.get("name"), [], firewall=fw, subnet=there.end)
    return Sample(s, a, b, {"open": True, "blocked": False, "unknown": None}[back.state], there, back)


def _by(leg: Leg):
    return leg.hops[-1].by if leg.hops else []


def _last(leg: Leg):
    return {"subnet": leg.ctx.get("last"), "route": leg.ctx.get("last_route")}


# ---------------------------------------------------------------- verdicts


def verdict(path, today: Answer, after: Answer) -> str:
    if path["want"] == "open":
        if after.state == "open":
            return "works"
        if after.state == "unknown":
            return "unsure"
        if today.state == "open":
            return "breaks"
        if today.state == "unknown":
            return "unsure"
        return "missing" if path["new"] else "broken"
    if after.state in ("closed", "absent"):
        return "shut"
    if after.state == "unknown":
        return "unsure"
    return "stays_open" if today.state in ("open", "partly") else "opens"


def show_answer(path, a: Answer, like: Sample | None = None) -> dict:
    """`like`: show the same pair of addresses as the other side of the plan, where it was tried here too."""
    s = a.worst(path["want"])
    if like:
        s = next((x for x in a.samples if (x.src, x.dst) == (like.src, like.dst)), None) or next((x for x in a.samples if x.src == like.src), s)
    trace = None
    if s:
        trace = {
            "source": str(s.src),
            "target": str(s.dst) if s.dst else None,
            "subnet": s.subnet.name,
            "name": {"hops": [h.show() for h in a.name.hops], "arrived": a.name.state == "open"} if a.name else None,
            "request": {"hops": [h.show() for h in s.request.hops], "arrived": s.request.state == "open"} if s.dst else None,
            "reply": {"hops": [h.show() for h in s.reply.hops], "arrived": s.reply.state == "open"} if s.reply else None,
        }
    bad = [x for x in a.samples if x.open is not (path["want"] == "open")]
    fragile = path["want"] == "closed" and a.state == "closed" and half_open(a)
    if fragile:
        s = next(x for x in a.samples if x.reply and x.request.state == "open")
    return {
        "state": a.state,
        "text": ("Closed only because the reply gets lost. " if fragile else "") + (a.text or reason(a, s)),
        "fragile": fragile,
        "trace": trace,
        "tried": a.tried,
        "starts": len({x.subnet.address for x in a.samples}),
        "failing": sorted({x.subnet.address for x in bad}),
        "failing_names": sorted({x.subnet.name for x in bad}),
    }


def half_open(a: Answer) -> bool:
    return any(x.reply and x.request.state == "open" and x.open is False for x in a.samples)


def reason(a: Answer, s: Sample | None) -> str:
    """The hop that decided it, in one sentence."""
    if s is None:
        return ""
    if s.dst is None:
        return a.name.hops[-1].text if a.name and a.name.hops else ""
    if s.request.state != "open":
        return s.request.hops[-1].text
    if s.reply and s.reply.state != "open":
        return "The request arrives, the reply does not. " + s.reply.hops[-1].text
    if s.request.allowed:
        _, collection, rule = s.request.allowed[-1]
        return f"Firewall rule {rule} in {collection} lets it through."
    return "The request arrives and the reply comes back."


class Checker:
    """Holds today's answers, so that a search over many edits asks only for the changed side."""

    def __init__(self, plan: Plan, paths: list[dict]):
        self.plan, self.paths = plan, paths
        self.today = Estate(plan.before, plan.after)
        self.before = {p["id"]: ask(self.today, p) for p in paths}

    def estate(self, changes) -> Estate:
        return Estate(apply_changes(self.plan, changes), self.plan.before)

    def judge(self, changes, only=None):
        e = self.estate(changes)
        answers = {p["id"]: ask(e, p) for p in self.paths if only is None or p["id"] in only}
        return e, answers, {p["id"]: verdict(p, self.before[p["id"]], answers[p["id"]]) for p in self.paths if p["id"] in answers}


def check(plan: Plan, raw_paths, changes=None, causes=True) -> dict:
    from .repair import cause_of

    paths, changes = clean_paths(raw_paths), changes or {}
    c = Checker(plan, paths)
    e, answers, verdicts = c.judge(changes)
    rows, until = [], time.monotonic() + 2
    for p in paths:
        v = verdicts[p["id"]]
        row = {**p, "verdict": v, "today": show_answer(p, c.before[p["id"]], answers[p["id"]].worst(p["want"])), "after": show_answer(p, answers[p["id"]]), "causes": []}
        if causes and v in ("breaks", "opens") and time.monotonic() < until:
            row["causes"] = cause_of(c, p, changes, until)
        rows.append(row)
    unlisted, scan_note = scan(c.today, e, paths)
    actions = list(plan.actions.values())
    bad = [v for v in verdicts.values() if v not in GOOD]
    found = findings(c.today, e)
    decision = "stop" if any(v in ("breaks", "opens") for v in verdicts.values()) or any(f["level"] == "refused" for f in found) else "look" if bad else "go"
    return {
        "counts": {k: actions.count(k) for k in ("create", "update", "delete", "replace")},
        "other_changes": sum(1 for n in plan.not_read if n["action"] != "no-op"),
        "decision": decision if paths else "no_paths",
        "paths": rows,
        "findings": found,
        "unlisted": unlisted,
        "scan_note": scan_note,
        "not_read": [n for n in plan.not_read if n["network"]],
        "changes": [{"address": a, "action": plan.actions[a], "type": (plan.after.get(a) or plan.before[a]).type} for a in plan.changed],
        "terraform_version": plan.terraform_version,
    }


# ---------------------------------------------------------------- changed paths nobody wrote down


def scan(today: Estate, after: Estate, paths) -> tuple[list[dict], str]:
    """Tries every pair of subnets on a few ports in both estates and lists the pairs whose answer changes."""
    usable = [a for a, s in after.subnets.items() if not s.role and a in today.subnets]
    note = ""
    if len(usable) > MAX_SCAN_SUBNETS:
        note = f"Only the first {MAX_SCAN_SUBNETS} of {len(usable)} subnets were compared."
        usable = usable[:MAX_SCAN_SUBNETS]
    listed = set()
    for p in paths:
        for e in (today, after):
            found = ends(e, p["to"])
            if found:
                targets = {s.address for s in found[0]}
            else:
                a = ip(p["to"]) or ip(e.address_of(p["to"]) or "")
                targets = {s.address for s in e.subnets.values() if a and inside(a, s.cidrs)}
            for f in p["from"]:
                start = ends(e, f)
                listed |= {(s.address, t, p["port"]) for s in (start[0] if start else []) for t in targets}
    out = []
    until, done = time.monotonic() + MAX_SCAN_SECONDS, 0
    for a in usable:
        for b in usable:
            if a == b:
                continue
            if time.monotonic() > until:
                break
            done += 1
            rows: dict[tuple, dict] = {}
            for port in SCAN_PORTS:
                if (a, b, port) in listed:
                    continue
                probe = {"from": [a], "to": b, "port": port, "want": "open"}
                x, y = (_quick(e, probe) for e in (today, after))
                if x == y:
                    continue
                full = ask(after, probe)
                why = reason(full, full.worst("closed" if y != "closed" else "open"))
                if (x, y, why) in rows:
                    rows[x, y, why]["ports"].append(port)
                    continue
                s, t = after.subnets[a], after.subnets[b]
                names = {"from_name": f"{s.name}, {s.net.name}", "to_name": f"{t.name}, {t.net.name}"}
                rows[x, y, why] = {"from": a, "to": b, **names, "ports": [port], "today": x, "after": y, "why": why}
            out += rows.values()
    pairs = len(usable) * (len(usable) - 1)
    if done < pairs:
        note = f"Time ran out after {done} of {pairs} pairs of subnets."
    out.sort(key=lambda r: r["after"] == "closed")
    return out, note


def _quick(e: Estate, probe) -> str:
    """Two addresses per subnet are enough to see a change here; the listed paths get the full count."""
    s, t = e.subnets[probe["from"][0]], e.subnets[probe["to"]]
    if not s.cidrs or not t.cidrs:
        return "unknown"
    answers = set()
    for a in _ends_of(s):
        for b in _ends_of(t):
            answers.add(connect(e, s, a, b, probe["port"], [], [], [t.net]).open)
    return "open" if answers == {True} else "closed" if answers == {False} else "partly" if True in answers else "unknown"


def _ends_of(s: Subnet):
    c = s.cidrs[0]
    return [c.network_address + 4, c.broadcast_address - 1] if c.prefixlen < 29 else [c.network_address]


# ---------------------------------------------------------------- what the cloud will refuse, and overlaps


def findings(today: Estate, after: Estate) -> list[dict]:
    out = []
    for n in after.nets.values():
        peers = [(p, other) for p, other in after.peerings.get(n.address, [])]
        new = {p.address for p, _ in peers if p.address not in today.res}
        for i, (p, a) in enumerate(peers):
            clash = next((x for x in n.cidrs for y in a.cidrs if x.overlaps(y)), None)
            if clash and p.address in new:
                out.append({"level": "refused", "text": f"Azure will refuse the peering {p.values.get('name')}: {n.name} and {a.name} share addresses.", "by": [p.address]})
            for q, b in peers[i + 1 :]:
                if {p.address, q.address} & new and any(x.overlaps(y) for x in a.cidrs for y in b.cidrs):
                    out.append({"level": "refused", "text": f"Azure will refuse a second peering on {n.name}: {a.name} and {b.name} share addresses.", "by": [p.address, q.address]})
            back = next((b for b, m in after.peerings.get(a.address, []) if m is n), None)
            if p.values.get("use_remote_gateways") and p.address in new and not (back and back.values.get("allow_gateway_transit")):
                out.append({"level": "refused", "text": f"Azure will refuse the peering {p.values.get('name')}: it uses the gateway of {a.name}, and the peering back does not share it.", "by": [p.address]})
        zones: dict[str, str] = {}
        if n.cloud == "azure":
            for zone, link in after.zone_links(n):
                if zone in zones:
                    out.append({"level": "refused", "text": f"Azure will refuse the link {link.values.get('name')}: {n.name} is already linked to a zone named {zone}.", "by": [link.address]})
                zones[zone] = link.address
    for g in after.of("azurerm_network_security_group"):
        for way in ("inbound", "outbound"):
            used: dict[int, str] = {}
            for rule, address in after.nsg_rules(g, way):
                number = int(rule.get("priority") or 0)
                if number in used and address not in today.res:
                    out.append({"level": "refused", "text": f"Azure will refuse rule {rule.get('name')}: {g.values.get('name')} already has an {way} rule with priority {number}.", "by": [address]})
                used[number] = address
    joined = connected(after)
    nets = list(after.nets.values())
    for i, a in enumerate(nets):
        for b in nets[i + 1 :]:
            pair = next(((x, y) for x in a.cidrs for y in b.cidrs if x.overlaps(y)), None)
            if pair and joined.get(a.address) == joined.get(b.address):
                small, big = (a, b) if pair[0].prefixlen >= pair[1].prefixlen else (b, a)
                x, y = sorted(pair, key=lambda p: -p.prefixlen)
                out.append({"level": "risk", "text": f"{small.name} ({x}) uses addresses that belong to {big.name} ({y}). Both are now joined, so each router decides for itself which one it means.", "by": [small.address, big.address]})
    for a, (g, _) in after.subnet_nsg.items():
        s = after.subnets[a]
        if any(ps is s for _, _, ps in after.endpoints) and low(s.values.get("private_endpoint_network_policies")) not in ("enabled", "networksecuritygroupenabled"):
            out.append({"level": "risk", "text": f"Network security group {g.values.get('name')} does not protect the private endpoints in {s.name}: network policies on that subnet {policy_text(s.values)}.", "by": [s.address]})
    return out


def connected(e: Estate) -> dict[str, int]:
    """Which networks are joined by peering, transit gateway or VPN: the same number means joined."""
    group = {a: i for i, a in enumerate(e.nets)}

    def join(a, b):
        old, new = group[b], group[a]
        for k, v in group.items():
            if v == old:
                group[k] = new

    for n in e.nets.values():
        for _, _, other in e.links(n):
            join(n.address, other.address)
    for t in e.of("aws_ec2_transit_gateway"):
        members = [e.by_id(a.values.get("vpc_id")) for a in e.of("aws_ec2_transit_gateway_vpc_attachment") if a.values.get("transit_gateway_id") == t.values.get("id")]
        members = [m.address for m in members if m]
        for v in e.of("aws_vpn_connection"):
            if v.values.get("transit_gateway_id") == t.values.get("id"):
                for g in e.of("azurerm_virtual_network_gateway"):
                    s = e.subnet_ids.get(low(first(g.values.get("ip_configuration")).get("subnet_id")))
                    if s and any(x.values.get("gateway_address") in (v.values.get("tunnel1_address"), v.values.get("tunnel2_address")) for _, x, _ in e.connections(g)):
                        members.append(s.net.address)
        for m in members[1:]:
            join(members[0], m)
    for p in e.of("aws_vpc_peering_connection"):
        ends_ = [e.by_id(p.values.get(k)) for k in ("vpc_id", "peer_vpc_id")]
        if all(ends_):
            join(ends_[0].address, ends_[1].address)
    return group


__all__ = ["check", "Checker", "clean_paths", "GOOD", "prefixes"]
