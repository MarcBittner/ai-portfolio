"""Turn verdicts and traces into what the screen shows."""

from __future__ import annotations

from .network import Network, show_clock
from .plan import Rehearsal, Verdict, headline, judge_all
from .state import State
from .trace import Outcome, Result

VENDORS = {"junos": "Junos", "huawei": "CloudEngine", "asa": "ASA"}


def screen(r: Rehearsal, focus: str | None) -> dict:
    net = r.net
    verdicts = judge_all(r)
    chosen = next((v for v in verdicts if v.window.id == focus), verdicts[0] if verdicts else None)
    return {
        "windows": [_window(net, v) for v in verdicts],
        "focus": _focus(r, chosen) if chosen else None,
        "map": _map(net),
        "targets": net.targets(),
        "warnings": net.warnings,
        "devices": [
            {"name": d.name, "file": d.file, "vendor": VENDORS[d.vendor], "lines": len(d.lines),
             "unread": [{"line": n, "text": t} for n, t in d.unread[:200]]}
            for d in net.devices.values()
        ],
    }  # fmt: skip


def _window(net: Network, v: Verdict) -> dict:
    w = v.window
    return {
        "id": w.id, "title": w.title, "start": show_clock(w.start), "end": show_clock(w.end), "minutes": w.minutes,
        "down": w.down, "fixed": w.fixed, "status": v.status, "headline": headline(v, net),
        "fails_alone": v.fails_alone, "move_to": show_clock(v.move_to) if v.move_to is not None else None,
    }  # fmt: skip


def _focus(r: Rehearsal, v: Verdict) -> dict:
    views = [
        {
            "label": f"{show_clock(x.start)} to {show_clock(x.end)}: {', '.join(sorted(x.down))} down",
            "down": sorted(x.down),
            "broken": x.broken,
            "services": _services(r, x.down),
            "blocked": _blocked(r.state(x.down)),
            "standby": _standby(r.state(x.down)),
        }
        for x in v.views
    ]
    return {
        "id": v.window.id,
        "views": views,
        "first": next((i for i, x in enumerate(v.views) if x.broken), 0),
        "before": {"services": _services(r, ()), "blocked": _blocked(r.state()),
                   "standby": _standby(r.state())},
        "warnings": list(dict.fromkeys([*v.warnings, *v.standing_loops, *v.loops, *_faults(r.state()), *_faults(r.state(v.window.down))])),
        "unread": [{"file": f, "line": n, "text": t} for f, n, t in v.unread[:50]],
    }


def _blocked(s: State) -> list[str]:
    return [c for end in s.stp_blocked for c in s.by_port[end].cables]


def _faults(s: State) -> list[str]:
    return s.bundle_faults + s.ospf_faults


def _standby(s: State) -> list[str]:
    return [n for n in s.live_nodes() if not s.forwards(n)]


def _services(r: Rehearsal, down) -> list[dict]:
    before = r.results()
    return [_service(r.net, x, before[n]) for n, x in r.results(down).items()]


def _service(net: Network, x: Result, before: Result) -> dict:
    f = x.failure or (before.failure if x.service.blocked else None)
    if x.service.blocked:
        was = f". Before, {before.failure.text}" if before.failure else ""
        text = f"Gets through, but must stay blocked{was}" if x.delivered else f"Blocked: {f.text}" if f else "Blocked"
    elif x.ok:
        text = "Works both ways"
    else:
        text = f"{'The reply is lost' if x.direction == 'reply' else 'The request is lost'}: {f.text}"
    return {
        "name": x.service.name,
        "from": x.service.src,
        "to": x.service.dst_label,
        "port": f"{x.service.proto}/{x.service.port}" if x.service.port else x.service.proto,
        "packet": x.service.size,
        "expect": "blocked" if x.service.blocked else "works",
        "ok": x.ok,
        "was_ok": before.ok,
        "moved": _path(x.there) != _path(before.there),
        "text": text,
        "file": f.file if f else "",
        "line": f.line if f else 0,
        "there": _hops(net, x.there),
        "back": _hops(net, x.back),
        "cables": sorted(set(x.cables())),
    }


def _path(o: Outcome) -> list[tuple[str, str]]:
    return [(h.node, h.out) for h in o.hops]


def _hops(net: Network, o: Outcome | None) -> list[dict]:
    out = []
    for h in o.hops if o else []:
        d = next((d for d in net.devices.values() if d.file == h.file), None)
        out.append({"node": h.node, "out": h.out if h.out != "nic" else "", "why": h.why, "file": h.file, "line": h.line,
                    "text": d.text(h.line) if d else "",
                    "via": [n for i, n in enumerate(h.via) if h.via.index(n) == i and n != h.node]})  # fmt: skip
    return out


# ---- the drawing


def _layer(net: Network, node: str) -> int:
    if node in net.providers:
        return 1
    if node in net.hosts:
        return 0 if net.hosts[node].internet else 6
    d = net.devices[net.nodes[node]]
    if d.vendor == "junos":
        return 2
    if d.vendor == "asa":
        return 3
    return 4 if any(i.ip and (i.svi or not i.l2) and not i.name.startswith("Loop") for i in d.ifaces.values()) else 5


def _map(net: Network) -> dict:
    names = [*net.nodes, *net.providers, *(h.name for h in net.hosts.values() if not h.internet)]
    rows: dict[int, list[str]] = {}
    for n in names:
        rows.setdefault(_layer(net, n), []).append(n)
    near: dict[str, set[str]] = {n: set() for n in names}
    for c in net.cables:
        near[c.a[0]].add(c.b[0])
        near[c.b[0]].add(c.a[0])
    x = {n: (i + 0.5) / len(row) for row in rows.values() for i, n in enumerate(sorted(row))}
    order = sorted(rows)
    widest = max(len(row) for row in rows.values())
    # Pull every node towards its neighbours, as far as the boxes beside it allow.
    for sweep in range(16):
        for layer in order if sweep % 2 == 0 else reversed(order):
            row = rows[layer]
            gap = min(1 / len(row), 2 / widest)
            want = {n: sum(x[m] for m in near[n]) / len(near[n]) if near[n] else x[n] for n in row}
            row.sort(key=lambda n: (want[n], n))
            groups: list[list[float]] = []  # [mean, count] of boxes that touch each other
            for i, n in enumerate(row):
                groups.append([want[n] - i * gap, 1])
                while len(groups) > 1 and groups[-2][0] >= groups[-1][0]:
                    b, a = groups.pop(), groups.pop()
                    groups.append([(a[0] * a[1] + b[0] * b[1]) / (a[1] + b[1]), a[1] + b[1]])
            flat = [mean for mean, count in groups for _ in range(int(count))]
            for i, n in enumerate(row):
                x[n] = min(max(flat[i], gap / 2), 1 - gap * (len(row) - 0.5)) + i * gap
    kinds = {"provider": "provider", "host": "host"}
    return {
        "rows": len(order),
        "nodes": [
            {"name": n, "x": round(x[n], 4), "row": order.index(_layer(net, n)),
             "kind": kinds.get(net.kind(n)) or VENDORS[net.kind(n)]}
            for n in names
        ],
        "cables": [{"id": c.id, "a": c.a[0], "b": c.b[0], "name": c.name or ""} for c in net.cables],
    }  # fmt: skip
