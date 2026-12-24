"""Write the order of work for a window. The drain commands are applied to the configs and rehearsed step by step."""

from __future__ import annotations

from dataclasses import dataclass, field

from . import merge
from .model import Device
from .network import load, show_clock
from .plan import Rehearsal, deadline, headline
from .state import State


class NotReady(ValueError):
    pass


@dataclass
class Step:
    title: str
    device: str
    commands: list[str]
    result: str = ""


@dataclass
class Runbook:
    title: str
    before: list[Step]
    drain: list[Step]
    quiet: str
    work: str
    stop_if: list[str]
    back: list[Step]
    restored: bool
    skipped: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def build(files: dict[str, str], window_id: str) -> Runbook:
    net = load(files)
    until = deadline()
    r = Rehearsal(net, until)
    w = next(x for x in net.windows if x.id == window_id)
    v = r.judge(w)
    if v.status == "nogo":
        raise NotReady(f"No runbook for a window that does not pass. {headline(v, net)}")
    normal, during = r.state(), r.state(w.down)
    overlaps = list(dict.fromkeys([frozenset(w.down), *(x.down for x in v.views)]))

    order = [(n, *_drain(normal, n)) for n in w.down]
    moved: dict[str, str] = {}
    current = dict(files)
    active: dict[str, str] = {}

    def crossing(rr: Rehearsal) -> list[str]:
        base = r.results()
        out = []
        for name, res in rr.results((), active).items():
            wires = set(res.cables())
            named = {c.id for c in net.cables if c.name in w.down}
            if base[name].ok and not res.service.blocked and (set(w.down) & res.nodes() or wires & named):
                out.append(name)
        return out

    # Whatever is only plugged into the box we take away loses its links too, so its traffic has to move first.
    for node in net.nodes:
        if node in w.down or not normal.forwards(node):
            continue
        ups = [ln.far(node)[0] for ln in normal.links if node in (ln.a[0], ln.b[0])]
        switches = {n for n in ups if n in net.nodes and normal.dev(n).is_switch}
        if switches and switches <= set(w.down) and not normal.dev(node).is_switch:
            moved[node] = next(iter(switches))
            order.insert(0, (node, *_drain(normal, node)))
    order.sort(key=lambda x: (x[0] in w.down, normal.dev(x[0]).vendor != "asa" if x[0] in net.nodes else True))

    drain: list[Step] = []
    back: list[Step] = []
    skipped: list[str] = []
    for node, blocks, switch_to in order:
        title = f"Move traffic off {node}"
        if node in moved:
            title += f", which is only connected to {moved[node]}"
        trial, units = dict(current), dict(active)
        if switch_to:
            units[node.split("/")[0]] = switch_to
        else:
            for device, commands, _ in blocks:
                d = net.devices[device]
                trial[d.file] = merge.apply(d.vendor, trial[d.file], commands)
        # Traffic has to survive the drained state with the box still up, once it is off, and while other windows overlap.
        after = Rehearsal(load(trial), until)
        lost = [n for n, x in after.results((), units).items() if not x.ok and r.results()[n].ok]
        for down in overlaps:
            lost += [n for n in after.broken(down) if n not in lost]
        if lost:
            skipped.append(
                f"Do not move traffic off {node} by hand: it would cut {', '.join(lost)} during the window. "
                "Its traffic moves by itself when the work starts"
            )
            continue
        current, active = trial, units
        for device, commands, undo in blocks:
            d = net.devices.get(device.split("/")[0]) or net.devices[device]
            drain.append(Step(title, device, _wrap(d, commands)))
            back.insert(0, Step(f"Bring {node} back into service", node if switch_to else device, _wrap(d, undo)))
        if blocks:
            drain[-1].result = f"Rehearsed: all {len(net.services)} checks hold after this step."

    if not drain:
        quiet = "Nothing to drain by command."
    else:
        rest = crossing(Rehearsal(load(current), until))
        what = " and ".join(w.down)
        quiet = (
            f"Rehearsed: no service crosses {what} any more. Check that its port counters agree before you touch it."
            if not rest else f"Rehearsed: {', '.join(rest)} still cross {what}; that traffic moves only when it goes down."
        )  # fmt: skip

    undone = dict(current)
    for s in back:
        d = net.devices[s.device.split("/")[0]] if s.device not in net.devices else net.devices[s.device]
        undone[d.file] = merge.apply(d.vendor, undone[d.file], [c for c in s.commands if c not in NOISE])
    again = Rehearsal(load(undone), until)
    restored = _paths(again) == _paths(r)

    ours = [x for x in w.down if x in net.nodes]
    work = f"{w.title}: {' and '.join(w.down)}, {show_clock(w.start)} to {show_clock(w.end)}."
    if not ours:
        work += " The work is done by someone else; wait for their all-clear."
    return Runbook(
        f"{w.title} ({', '.join(w.down)}), {show_clock(w.start)} to {show_clock(w.end)}",
        _checks(r, normal, during), drain, quiet, work, _stop_if(r, w), back, restored, skipped, v.warnings,
    )  # fmt: skip


NOISE = ("commit",)


def _wrap(d: Device, commands: list[str]) -> list[str]:
    return [*commands, "commit"] if d.vendor in ("huawei", "junos") else commands


def _paths(r: Rehearsal) -> dict:
    return {n: (x.ok, [(h.node, h.out) for o in (x.there, x.back) if o for h in o.hops]) for n, x in r.results().items()}


def _drain(s: State, node: str) -> tuple[list[tuple[str, list[str], list[str]]], str | None]:
    """[(device, commands, commands that undo them)] and, for a firewall pair, the unit that takes over."""
    net = s.net
    if node in net.nodes:
        d = s.dev(node)
        if d.vendor == "asa":
            if not d.failover or s.active[d.name] != node:
                return [], None
            other = f"{d.name}/{'secondary' if node.endswith('/primary') else 'primary'}"
            return [(other, ["failover active"], ["failover active"])], other
        commands, undo = _drain_huawei(s, node, d) if d.vendor == "huawei" else _drain_junos(d)
        return ([(node, commands, undo)] if commands else []), None
    if node in net.providers:
        out = []
        for router, provider, group in s.sessions:
            if provider == node:
                path = f"protocols bgp group {group}"
                out.append((router, [f"deactivate {path}"], [f"activate {path}"]))
        return out, None
    cable = next(c for c in net.cables if c.name == node)
    out = []
    for n, port in (cable.a, cable.b):
        if n not in net.nodes:
            continue
        d = s.dev(n)
        i = d.ifaces[port]
        if d.vendor == "huawei" and i.ospf_area:
            old = f" ospf cost {i.ospf_cost}" if i.ospf_cost else " undo ospf cost"
            out.append((n, [f"interface {port}", " ospf cost 65535"], [f"interface {port}", old]))
        elif d.vendor == "junos" and d.ifaces.get(f"{port}.0") and d.ifaces[f"{port}.0"].ospf_area:
            u = d.ifaces[f"{port}.0"]
            path = f"protocols ospf area {u.ospf_area} interface {u.name} metric"
            out.append((n, [f"set {path} 65535"], [f"set {path} {u.ospf_cost}" if u.ospf_cost else f"delete {path}"]))
    return out, None


def _drain_huawei(s: State, node: str, d: Device) -> tuple[list[str], list[str]]:
    commands, undo = [], []
    if any(n != node and root == node for n, root in s.stp_root.items()):
        commands.append("stp instance 0 priority 61440")
        undo.append(d.text(d.stp_line) if d.stp_line else "undo stp instance 0 priority")
    for i in d.ifaces.values():
        for v in i.vrrp:
            commands += [f"interface {i.name}", f" vrrp vrid {v.vrid} priority 1"]
            old = f" vrrp vrid {v.vrid} priority {v.priority}" if v.priority_line else f" undo vrrp vrid {v.vrid} priority"
            undo += [f"interface {i.name}", old]
    if d.ospf and d.text(d.ospf_line).startswith("ospf") and any(b[0] != node for b in s.adjacency.get(node, [])):
        commands += [d.text(d.ospf_line), " stub-router"]
        undo += [d.text(d.ospf_line), " undo stub-router"]
    return commands, undo


def _drain_junos(d: Device) -> tuple[list[str], list[str]]:
    commands, undo = [], []
    for g in d.bgp.values():
        if g.external:
            commands.append(f"deactivate protocols bgp group {g.name}")
            undo.append(f"activate protocols bgp group {g.name}")
    for i in d.ifaces.values():
        name, _, unit = i.name.partition(".")
        for v in i.vrrp:
            path = f"interfaces {name} unit {unit} family inet address {i.ip} vrrp-group {v.vrid} priority"
            commands.append(f"set {path} 1")
            undo.append(f"set {path} {v.priority}" if v.priority_line else f"delete {path}")
    if d.ospf and not d.ospf_overload:
        commands.append("set protocols ospf overload")
        undo.append("delete protocols ospf overload")
    return commands, undo


def _checks(r: Rehearsal, normal: State, during: State) -> list[Step]:
    """What to look at on the boxes that take over, with the answer the rehearsal expects."""
    net, out = r.net, []
    vrrp: dict[str, list[str]] = {}
    for (sid, vip), (node, name, _, v) in during.masters.items():
        old = next((m for (_, x), m in normal.masters.items() if x == vip), None)
        if old and old[0] != node:
            vrrp.setdefault(node, []).append(f"{name} vrid {v.vrid}")
    for node, groups in sorted(vrrp.items()):
        cmd = "display vrrp brief" if normal.dev(node).vendor == "huawei" else "show vrrp summary"
        out.append(Step("Backup gateways are listening", node, [cmd], f"Backup now, Master later: {', '.join(groups)}"))
    for name, unit in during.active.items():
        if normal.active.get(name) != unit:
            out.append(Step("The other firewall unit is healthy", normal.active[name], ["show failover"],
                            f"Other host: {unit.split('/')[1].title()} - Standby Ready"))  # fmt: skip
    lost = {(n, p) for n, p, _ in normal.sessions} - {(n, p) for n, p, _ in during.sessions}
    if any(p in net.providers for _, p in lost):
        for router, provider, _ in during.sessions:
            if provider in net.providers:
                heard = sorted({str(a[0]) for a in during.announced if a[1] == provider})
                ip = net.providers[provider].ip.ip
                out.append(Step("The remaining provider hears every prefix", router,
                                [f"show route advertising-protocol bgp {ip}"], f"Listed: {', '.join(heard)}"))  # fmt: skip
    roots = {(n, a, during.stp_root.get(n)) for n, a in normal.stp_root.items() if during.stp_root.get(n) not in (None, a)}
    for new in sorted({b for _, _, b in roots}):
        prio = during.dev(new).stp_priority
        out.append(Step("The next spanning tree root is the right one", new, ["display stp"],
                        f"CIST Bridge priority {prio}, so {new} becomes root"))  # fmt: skip
    for name, res in r.results(during.down).items():
        if res.service.size > 1500 and res.ok and not res.service.blocked:
            changed = [(h.node, h.out) for h in res.there.hops] != [(h.node, h.out) for h in r.results()[name].there.hops]
            hop = next((h for h in res.there.hops if h.node in net.nodes), None)
            nxt = res.there.hops[res.there.hops.index(hop) + 1] if hop else None
            if not changed or nxt is None or nxt.node not in net.nodes or during.dev(hop.node).vendor != "huawei":
                continue
            far = next((i.ip.ip for i in during.dev(nxt.node).ifaces.values()
                        if i.ip and i.ip.network == during.dev(hop.node).ifaces[hop.out].ip.network), None)  # fmt: skip
            if far:
                # 28 bytes are the IP and ICMP headers.
                out.append(Step("The backup path takes full-size packets", hop.node,
                                [f"ping -f -s {res.service.size - 28} {far}"], "0.00% packet loss"))  # fmt: skip
    return out


def _stop_if(r: Rehearsal, w) -> list[str]:
    """Boxes that had a stand-in before the window and have none during it."""
    out = []
    for x in [*r.net.nodes, *r.net.providers]:
        if x in w.down:
            continue
        usual = set(r.broken([x]))
        extra = [n for n in r.broken([*w.down, x]) if n not in usual]
        if extra:
            out.append(f"{x}: losing it now would hit {', '.join(extra)}")
    return out


def as_text(b: Runbook) -> str:
    out = [f"# {b.title}", ""]
    for w in b.warnings:
        out += [f"Note: {w}.", ""]

    def section(title: str, steps: list[Step], expect: str) -> None:
        out.extend([f"## {title}", ""])
        last = ""
        for s in steps:
            if s.title != last:
                out.extend([f"{s.title}:", ""])
            last = s.title
            out.extend([f"On {s.device}:", "", *(f"    {c}" for c in s.commands), ""])
            if s.result:
                out.extend([f"{expect}{s.result}", ""])

    section("1. Before you start", b.before, "Expect: ")
    section("2. Move the traffic", b.drain, "")
    for x in b.skipped:
        out += [f"{x}.", ""]
    out += [b.quiet, "", "## 3. Do the work", "", b.work, "", "## 4. Stop and go back if one of these fails", ""]
    out += [f"- {x}" for x in b.stop_if] or ["- Nothing loses its last backup in this window."]
    out.append("")
    section("5. Put it back", b.back, "")
    out.append("Rehearsed: after these commands every service is on its usual path again." if b.restored
               else "Not proven: after these commands some service is on a different path than before.")  # fmt: skip
    return "\n".join(out) + "\n"
