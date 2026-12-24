"""Find the smallest set of config changes that lets a window pass, and prove it by rehearsing the changed configs."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from . import merge
from .model import Device, Iface
from .network import Network, Window, load
from .plan import Rehearsal, deadline
from .state import State
from .trace import Failure, Result

ROUNDS = 12


@dataclass
class Evidence:
    file: str
    line: int
    text: str


@dataclass
class Fix:
    device: str
    file: str
    vendor: str
    commands: list[str]
    why: str
    service: str
    evidence: list[Evidence] = field(default_factory=list)


@dataclass
class Repair:
    fixes: list[Fix]
    files: dict[str, str]
    left: list[tuple[str, str]]  # service, why nothing safe was found


def patch(files: dict[str, str], fixes: list[Fix]) -> dict[str, str]:
    out = dict(files)
    for f in fixes:
        out[f.file] = merge.apply(f.vendor, out[f.file], f.commands)
    return out


def repair(files: dict[str, str], window_id: str) -> Repair:
    until = deadline()
    net = load(files)
    window = next(w for w in net.windows if w.id == window_id)
    fine_before = {n for n, r in Rehearsal(net, until).results().items() if r.ok}
    fixes: list[Fix] = []
    left: dict[str, str] = {}
    for _ in range(ROUNDS):
        r = Rehearsal(load(patch(files, fixes)), until)
        loops = {*r.state().loops, *r.state(window.down).loops}
        todo = [n for n in r.broken(window.down) if n not in left]
        if not todo:
            break
        name = todo[0]
        now = r.results(window.down)[name]
        offered = propose(r, window, name)
        if isinstance(offered, str):
            left[name] = offered
            continue
        trial = Rehearsal(load(patch(files, [*fixes, *offered])), until)
        harmed = fine_before - {n for n, x in trial.results().items() if x.ok}
        after = trial.results(window.down)[name]
        looped = [x for x in (*trial.state().loops, *trial.state(window.down).loops) if x not in loops]
        if looped:
            left[name] = f"the obvious change would close a switching loop: {looped[0]}"
        elif harmed:
            left[name] = f"the obvious change would break {', '.join(sorted(harmed))} in normal running"
        elif not after.ok and _same(now, after):
            left[name] = f"{_reason(after)}. A change was tried and did not help"
        else:
            fixes += offered
    fixes = _needed(files, fixes, window, until)
    last = Rehearsal(load(patch(files, fixes)), until)
    for x in last.state(window.down).loops:
        if x not in last.state().loops:
            left.setdefault("Switching loop", x)
    return Repair(fixes, patch(files, fixes), list(left.items()))


def _reason(r: Result) -> str:
    return r.failure.text if r.failure else "the traffic gets through although it must stay blocked"


def _same(a: Result, b: Result) -> bool:
    return _reason(a) == _reason(b)


def _needed(files, fixes: list[Fix], window: Window, until: float) -> list[Fix]:
    """Drop every change the window also passes without."""
    target = set(Rehearsal(load(patch(files, fixes)), until).broken(window.down))
    keep = list(fixes)
    for f in fixes:
        fewer = [x for x in keep if x is not f]
        if set(Rehearsal(load(patch(files, fewer)), until).broken(window.down)) <= target:
            keep = fewer
    return keep


def propose(r: Rehearsal, window: Window, name: str) -> list[Fix] | str:
    net, state = r.net, r.state(window.down)
    before, now = r.results()[name], r.results(window.down)[name]
    if state.stuck and any(d in {n.split("/")[0] for n in now.nodes() | before.nodes()} for d in state.stuck):
        return [_monitor(net.devices[d], names, name) for d, names in state.stuck.items()]
    if now.service.blocked:
        return _close(net, state, before, now, name)
    f = now.failure
    assert f is not None
    if f.kind == "arp" and f.data.get("gaps"):
        return _vlans(net, state, r.state(), f, name)
    if f.kind == "mtu" and "carrier" not in f.data and "host" not in f.data:
        return _mtu(net, state, before, f, name)
    if f.kind == "acl" and f.data.get("acl"):
        donor = _twin(net, state, before, f.node, f.data["iface"])
        if donor:
            return _copy_filter(net, donor[0], donor[1], state.dev(f.node), f.data["iface"], name)
    if f.kind == "unannounced":
        return _announce(net, r.state(), state, f, name)
    if f.kind == "route" and f.data.get("dst"):
        return _static(net, state, f, name)
    return f"{f.text}. No config change found that is safe to suggest"


def _monitor(d: Device, names: list[str], service: str) -> Fix:
    why = (f"{d.name} keeps its traffic on a unit whose links are dead. Subinterfaces are not watched unless the config "
           "says so, so the other unit never takes over.")  # fmt: skip
    return Fix(d.name, d.file, d.vendor, [f"monitor-interface {n}" for n in names], why, service,
               [Evidence(d.file, d.failover_line, d.text(d.failover_line))])  # fmt: skip


def _vlans(net: Network, state: State, normal: State, f: Failure, service: str) -> list[Fix]:
    out = []
    for sw, port, vlan in f.data["gaps"]:
        d = state.dev(sw)
        i = d.ifaces[port]
        commands = [] if vlan in d.vlans else [f"vlan batch {vlan}"]
        if not i.carries(vlan):
            commands += [f"interface {port}", f" port trunk allow-pass vlan {vlan}"]
        far = state.by_port[(sw, port)].far(sw)[0]
        evidence = [Evidence(d.file, i.allowed_line or i.line, d.text(i.allowed_line or i.line))]
        for ln in normal.links:
            for node, p in (ln.a, ln.b):
                twin = normal._switchport(node, p)
                if node != sw and twin and ln.far(node)[0] == far and twin.trunk and twin.carries(vlan):
                    o = normal.dev(node)
                    evidence.append(Evidence(o.file, twin.allowed_line, o.text(twin.allowed_line)))
        why = f"The link from {sw} to {far} takes over, and VLAN {vlan} was never added to it."
        out.append(Fix(sw, d.file, d.vendor, commands, why, service, evidence[:2]))
    return out


def _mtu(net: Network, state: State, before: Result, f: Failure, service: str) -> list[Fix] | str:
    d = state.dev(f.node)
    if "jumbo" in f.data:
        port = f.data["jumbo"]
        why = f"{f.node} {port} is on the backup path and drops large frames."
        return [Fix(f.node, d.file, d.vendor, [f"interface {port}", " jumboframe enable 9216"], why, service,
                    [Evidence(d.file, f.line, d.text(f.line))])]  # fmt: skip
    need, name = f.data["need"], f.data["iface"]
    sid = state.l3[(f.node, name)]
    carrier = min((ln.mtu for ln in state.links if state.segment.get(("w", ln.id, f.node, d.ifaces[name].tag)) == sid),
                  default=9216)  # fmt: skip
    if carrier < need:
        return f"{f.text}, and the circuit itself carries {carrier} at most. Ask the carrier, or pause this service for the window"
    out = []
    for (node, iface), s in sorted(state.l3.items(), key=lambda x: x[0] != (f.node, name)):
        if s != sid or node not in net.nodes:
            continue
        o = state.dev(node)
        i = o.ifaces[iface]
        if i.ip_mtu >= need:
            continue
        line = i.mtu_line or i.line
        shown = o.text(line) if i.mtu_line else f"{o.text(line)} (no mtu line, so {i.ip_mtu})"
        why = (f"The backup path runs over {node} {iface}, which stops at {i.ip_mtu} bytes. Routing stays up and small "
               f"pings pass, but {need} byte packets are dropped. Both ends need the same value.")  # fmt: skip
        out.append(Fix(node, o.file, o.vendor, _mtu_commands(o, i, need), why, service, [Evidence(o.file, line, shown)]))
    return out or f"{f.text}. No config change found that is safe to suggest"


def _mtu_commands(d: Device, i: Iface, need: int) -> list[str]:
    if d.vendor == "huawei":
        return [f"interface {i.name}", f" mtu {need}"]
    if d.vendor == "asa":
        return [f"mtu {i.nameif} {need}"]
    return [f"set interfaces {i.parent or i.name} mtu {need + (18 if i.tag else 14)}"]


def _twin(net: Network, state: State, before: Result, node: str, iface: str) -> tuple[Device, Iface] | None:
    """The device that had this subnet's job before the window."""
    mine = state.dev(node).ifaces[iface]
    for h in before.there.hops + (before.back.hops if before.back else []):
        if h.node not in net.nodes or net.nodes[h.node] == net.nodes[node]:
            continue
        d = net.devices[net.nodes[h.node]]
        for i in d.ifaces.values():
            if i.ip and mine.ip and i.ip.network == mine.ip.network and d.vendor == state.dev(node).vendor:
                return d, i
    return None


def _close(net: Network, state: State, before: Result, now: Result, service: str) -> list[Fix] | str:
    f = before.failure
    if f and f.kind == "acl" and f.data.get("acl") and f.node in net.nodes:
        donor = net.devices[net.nodes[f.node]]
        wanted = donor.ifaces[f.data["iface"]]
        for h in now.there.hops:
            if h.node not in net.nodes or net.nodes[h.node] == donor.name:
                continue
            d = net.devices[net.nodes[h.node]]
            for i in d.ifaces.values():
                if i.ip and wanted.ip and i.ip.network == wanted.ip.network and d.vendor == donor.vendor:
                    return _copy_filter(net, donor, wanted, d, i.name, service)
    return "the traffic gets through on the backup path, and no filter was found that could be copied safely"


def _copy_filter(net: Network, donor: Device, src: Iface, d: Device, iface: str, service: str) -> list[Fix] | str:
    acl = donor.acls.get(src.acl_in or "")
    if acl is None:
        return f"{d.name} filters traffic on {iface} that {donor.name} lets through. Decide by hand which one is right"
    i = d.ifaces[iface]
    commands: list[str] = []
    if d.vendor == "huawei":
        theirs = {_number(r.text): r.text for r in acl.rules}
        mine = {_number(r.text): r.text for r in d.acls[acl.name].rules} if acl.name in d.acls else {}
        if any(n is None for n in (*theirs, *mine)):
            return f"access list {acl.name} has rules without numbers; compare {donor.name} and {d.name} by hand"
        rules = [f" undo rule {n}" for n in mine if n not in theirs]
        rules += [f" {t}" for n, t in theirs.items() if mine.get(n) != t]
        if rules:
            commands += [donor.text(acl.line), *rules]
        if i.acl_in != acl.name:
            commands += [f"interface {iface}", f" traffic-filter acl {acl.name} inbound"]
    elif d.vendor == "junos":
        head = f"set firewall family inet filter {acl.name} "
        theirs_l = [ln.strip() for ln in donor.lines if ln.strip().startswith(head)]
        mine_l = [ln.strip() for ln in d.lines if ln.strip().startswith(head)]
        if not theirs_l:
            return f"copy filter {acl.name} from {donor.name} to {d.name} by hand"
        if theirs_l != mine_l:
            commands += [f"delete firewall family inet filter {acl.name}"] if mine_l else []
            commands += theirs_l
        if i.acl_in != acl.name:
            name, _, unit = iface.partition(".")
            commands.append(f"set interfaces {name} unit {unit} family inet filter input {acl.name}")
    if not commands:
        return f"{d.name} and {donor.name} have the same filter; decide by hand"
    why = f"{d.name} takes over as gateway on {iface} without the filter that {donor.name} applies there."
    evidence = [
        Evidence(d.file, i.line, f"{d.text(i.line)} (no filter)" if not i.acl_in else d.text(i.acl_in_line)),
        Evidence(donor.file, src.acl_in_line, donor.text(src.acl_in_line)),
    ]
    return [Fix(d.name, d.file, d.vendor, commands, why, service, evidence)]


def _number(rule: str) -> str | None:
    m = re.match(r"rule (\d+)", rule)
    return m[1] if m else None


def _announce(net: Network, normal: State, state: State, f: Failure, service: str) -> list[Fix] | str:
    dst = f.data["dst"]
    was = max((a for a in normal.announced if dst in a[0]), key=lambda a: a[0].prefixlen, default=None)
    if was is None:
        return f"{f.text}. No config change found that is safe to suggest"
    prefix, _, other, _, line = was
    o = normal.dev(other)
    evidence = Evidence(o.file, line, o.text(line))
    for p, provider, router in state.withheld:
        if p != prefix:
            continue
        d = state.dev(router)
        for g in d.bgp.values():
            for t in (t for e in g.exports for t in d.policies.get(e, []) if g.external and t.accept and t.prefix_lists):
                name = t.prefix_lists[0]
                have = d.prefix_lists.get(name, [])
                mine = [Evidence(d.file, have[-1][1], d.text(have[-1][1]))] if have else []
                why = f"{router} knows {prefix} but does not announce it to {provider}, so replies have no way back."
                return [Fix(router, d.file, d.vendor, [f"set policy-options prefix-list {name} {prefix}"], why, service,
                            [*mine, evidence])]  # fmt: skip
    donor = next((s for s in o.statics if s.prefix == prefix and s.nexthop), None)
    for router, provider, _ in state.sessions:
        d = state.dev(router)
        if provider in net.providers and donor and prefix not in state.rib[router] and d.vendor == "junos":
            why = f"{router} has no route to {prefix}, so it cannot announce it to {provider}."
            return [Fix(router, d.file, d.vendor, [f"set routing-options static route {prefix} next-hop {donor.nexthop}"],
                        why, service, [Evidence(o.file, donor.line, o.text(donor.line))])]  # fmt: skip
    return f"{f.text}. No border router is left that could announce it"


def _static(net: Network, state: State, f: Failure, service: str) -> list[Fix] | str:
    d = state.dev(f.node)
    for o in net.devices.values():
        if o.name == d.name or o.vendor != d.vendor or d.vendor == "asa":
            continue
        for s in o.statics:
            if s.nexthop is None or f.data["dst"] not in s.prefix:
                continue
            if not any(r.proto == "direct" and s.nexthop in p for p, r in state.rib[f.node].items()):
                continue
            if any(i.ip and i.ip.ip == s.nexthop for i in d.ifaces.values()):
                continue
            command = o.text(s.line) if d.vendor == "huawei" else \
                f"set routing-options static route {s.prefix} next-hop {s.nexthop}"  # fmt: skip
            why = f"{f.node} has no route to {f.data['dst']}; {o.name} has one that also works from here."
            return [Fix(f.node, d.file, d.vendor, [command], why, service, [Evidence(o.file, s.line, o.text(s.line))])]
    return f"{f.text}. No config change found that is safe to suggest"
