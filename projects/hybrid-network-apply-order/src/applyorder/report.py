"""What the page and the runbook show, built from the model's answers."""

from itertools import combinations
from time import monotonic

from .model import build, short
from .order import always_down, live, score, solve, why_here
from .plan import InputError

MAX_EDITS = 3
MAX_SECONDS = 15


def total(order):
    return sum(order.down.values())


def rank(m, order):
    return (sum(order.down[f.name] for f in m.flows if not f.allowed), total(order))


class Traces:
    """Many cells share one trace, so cells hold a number and the trace is sent once."""

    def __init__(self):
        self.seen, self.rows = {}, []

    def add(self, t):
        if t not in self.seen:
            self.seen[t] = len(self.rows)
            hops = [[{"where": h.where, "detail": h.detail, "source": short(h.source)} for h in path] for path in (t.forward, t.back)]
            self.rows.append({"up": t.up, "code": t.code, "reason": t.reason, "forward": hops[0], "back": hops[1]})
        return self.seen[t]

    def all(self, states):
        return [self.add(t) for t in states]


def phases(m, order):
    """The window runs from the first step that moves or drops traffic to the last one, and covers any bypass."""
    sig = lambda states: [t.signature for t in states]  # noqa: E731
    moving, before, mask = [], sig(m.states(m.start)), 0
    for n, moment in enumerate(order.moments):
        was_exposed = m.exposed(mask)
        mask |= 1 << m.bit[moment.id]
        after = sig(moment.after)
        if after != before or any(moment.counted) or was_exposed or m.exposed(mask) or m.bit[moment.id] in m.twins:
            moving.append(n)
        before = after
    if not moving:
        return ["any"] * len(order.moments), 0
    first, last = moving[0], moving[-1]
    names = ["before" if n < first else "window" if n <= last else "after" for n in range(len(order.moments))]
    span = order.moments[first : last + 1]
    return names, sum(x.minutes for x in span) + m.gap * (len(span) - 1)


def order_view(m, order, traces, whys=False):
    phase, window = phases(m, order)
    known = {f.name for f, a, b in zip(m.flows, m.states(m.start), order.final, strict=True) if not a.up and not b.up}
    lost = {f.name for f, t in zip(m.flows, order.final, strict=True) if not t.up}
    why = why_here(m, order.ids) if whys and not order.broken else {}
    mask, steps = 0, []
    for moment, name in zip(order.moments, phase, strict=True):
        mask |= 1 << m.bit[moment.id]
        hurt = [f.name for f, t in zip(m.flows, moment.after, strict=True) if not t.up and f.name not in known]
        stop = "no" if set(hurt) - lost else "cut" if hurt else "bypass" if m.exposed(mask) else "yes"
        steps.append({
            "id": moment.id, "phase": name, "stop": stop, "after": traces.all(moment.after), "during": traces.all(moment.during),
            "counted": moment.counted, "why": why.get(moment.id),
        })  # fmt: skip
    return {
        "steps": steps, "down": order.down, "window": window, "total": total(order),
        "worst": max(order.down.values()),
        "over": [f.name for f in m.flows if order.down[f.name] > f.allowed],
        "broken": [{"id": a, "needs": b} for a, b in order.broken],
    }  # fmt: skip


def choices(plans, site, bare, deadline):
    """Every set of offered edits, solved. The advice is the smallest set that costs the least downtime."""
    edits = bare.edits()[:MAX_EDITS]
    rows = []
    for size in range(len(edits) + 1):
        for picked in combinations(edits, size):
            m = build(plans, site, [e.id for e in picked]) if picked else bare
            m.deadline = deadline
            order = solve(m)
            rows.append({"edits": [e.id for e in picked], "down": order.down, "worst": max(order.down.values()), "rank": rank(m, order)})
    least = min(r["rank"] for r in rows)
    advice = next(r for r in rows if r["rank"] == least)
    for r in rows:
        del r["rank"]
    return edits, rows, advice["edits"]


def verdict(m, best, broken_end, better, count, least):
    flows = {f.name: f for f in m.flows}
    if broken_end:
        return "stop", f"Do not start. The plans themselves cut off {_list(broken_end)}.", "The order cannot fix this: it is still down when everything is applied."
    if not total(best):
        return "clean", "This order drops nothing.", "All listed traffic works after every step, and while each step runs."
    worst = max(best.down.values())
    over = [n for n, d in best.down.items() if d > flows[n].allowed]
    helps = "it comes down to" if least < worst else "fewer kinds of traffic go down, for up to"
    tail = f"With {count} edit{'s' if count > 1 else ''} {helps} {least:g} min." if better else "No edit this tool knows makes it better."
    if over:
        return "over", "No order of these steps avoids an outage.", f"The best one still has {_list(over)} down for up to {worst:g} min, more than the owners accept. {tail}"
    return "within", "No order avoids an outage, but the best one stays within what the owners accept.", f"The longest is {worst:g} min. {tail}"


def _list(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def analyse(plans, site, edits=(), order=None, run=None):
    bare = build(plans, site, [])
    m = build(plans, site, edits) if edits else bare
    if not m.changes:
        raise InputError("These plans change nothing, so there is no order to find.")
    bare.deadline = m.deadline = monotonic() + MAX_SECONDS
    traces = Traces()
    best = solve(m)
    offered, rows, advice = choices(plans, site, bare, m.deadline)
    # An edit that buys nothing in any combination is noise.
    helps = [e for e in offered if e.id in advice or e.id in edits]
    extra = [e for e in m.edits() if e.id in edits and e.id not in {x.id for x in helps}]
    start, end = m.states(m.start), m.states(m.end)
    broken_end = [f.name for f, a, b in zip(m.flows, start, end, strict=True) if a.up and not b.up]
    now = next((r for r in rows if set(r["edits"]) == set(edits)), None)
    better = bool(set(advice) - set(edits)) and (now is None or min(r["worst"] for r in rows) < now["worst"] or sum(now["down"].values()) > min(sum(r["down"].values()) for r in rows))
    kind, line, detail = verdict(m, best, broken_end, better, len(advice), min(r["worst"] for r in rows if r["edits"] == advice))
    idle = [f.name for f, a, b in zip(m.flows, start, end, strict=True) if not a.up and not b.up]
    if idle:
        detail += f" Left out: {_list(idle)}, which {'does' if len(idle) == 1 else 'do'} not work today and will not work after."
        if len(idle) == len(m.flows):
            kind, line = "stop", "Nothing to compare: none of the listed traffic works today."
            detail = "It does not work after the change either. Check the addresses, routes and tunnels in site.yaml. Press a cell to see where each one is lost."
    keep = {e.id for e in [*helps, *extra]}
    out = {
        "title": m.title, "site": m.site_name, "gap": m.gap,
        "flows": [{"name": f.name, "from": f.src, "to": f.dst, "proto": f.proto, "port": f.port, "allowed": f.allowed} for f in m.flows],
        "changes": {c.id: {
            "workspace": c.workspace, "address": c.address, "type": c.type, "action": c.action, "minutes": c.minutes, "note": c.note, "no_way_back": c.no_way_back,
            "unchecked": c.unchecked, "moves": bool(m.core >> m.bit[c.id] & 1), "gap_inside": c.action == "replace" and not c.create_first,
        } for c in m.changes},
        "start": traces.all(start), "end": traces.all(end),
        "verdict": {"kind": kind, "line": line, "detail": detail},
        "best": order_view(m, best, traces, whys=True),
        "usual": order_view(m, solve(m, one_at_a_time=True), traces),
        "as_written": rows[0]["worst"], "with_advice": min(r["worst"] for r in rows if r["edits"] == advice),
        "yours": order_view(m, score(m, _whole(m, order)), traces) if order else None,
        "edits": [{"id": e.id, "title": e.title, "why": e.why, "code": e.code, "on": e.id in edits} for e in [*helps, *extra]],
        "choices": [r for r in rows if set(r["edits"]) <= keep], "advice": advice,
        "always_down": idle,
        "blind": m.blind_spots(),
    }  # fmt: skip
    if run:
        out["run"] = _live_view(m, run, traces)
    out["traces"] = traces.rows
    return out


def _whole(m, order):
    if set(order) != set(m.bit) or len(order) != len(m.bit):
        raise InputError("Your order must hold every step once.")
    return order


def _live_view(m, run, traces):
    done, failed = run.get("done") or [], run.get("failed")
    x = live(m, done, failed)
    return {
        "done": done, "failed": failed, "now": traces.all(x.now), "down_now": x.down_now, "advice": x.advice, "slack": x.slack, "stays": x.stays, "spent": x.spent,
        "back": {"ids": x.back.ids, "down": x.back.down, "minutes": x.back.minutes + m.gap * len(x.back.ids)} if x.back else None,
        "rest": x.rest.ids,
    }  # fmt: skip


def _check(flow):
    if flow.proto == "tcp":
        return f"Test-NetConnection {flow.dst} -Port {flow.port}    # on {flow.src}: {flow.name}"
    return f"nc -zvu {flow.dst} {flow.port}    # on {flow.src}: {flow.name} (UDP: check a real answer too)"


def runbook(plans, site, edits=(), order=None):
    """A change record: for every step what to run, what to test, and how to undo it."""
    m = build(plans, site, edits)
    if not m.changes:
        raise InputError("These plans change nothing, so there is no order to find.")
    m.deadline = monotonic() + MAX_SECONDS
    chosen = score(m, _whole(m, order)) if order else solve(m)
    if chosen.broken:
        a, b = chosen.broken[0]
        raise InputError(f"This order cannot be run: {short(a)} needs {short(b)} first.")
    phase, window = phases(m, chosen)
    why = why_here(m, chosen.ids)
    out = [f"# {m.title}", "", f"{len(chosen.ids)} steps. Maintenance window: about {window:g} minutes, with {m.gap:g} minutes between steps.", ""]
    out += ["| Traffic | Allowed | Expected outage |", "|---|---|---|"]
    ended = [f.name for f, a, b in zip(m.flows, m.states(m.start), m.states(m.end), strict=True) if a.up and not b.up]
    never = always_down(m)
    for f in m.flows:
        lost = "does not come back" if f.name in ended else "not working today" if f.name in never else f"{chosen.down[f.name]:g} min"
        out.append(f"| {f.name} ({f.src} to {f.dst}, {f.proto} {f.port}) | {f.allowed:g} min | {lost} |")
    if ended:
        out += ["", f"**Do not start.** {_list(ended)} will be down when everything is applied."]
    if m.blind_spots():
        out += ["", "## Not checked", ""] + [f"- {line}" for line in m.blind_spots()]
    if edits:
        out += ["", "## Edit first", "", "Make these edits, plan again, and load the new plans to confirm this order.", ""]
        for e in m.edits():
            if e.id in edits:
                out += [f"**{e.title}.** {e.why}", "", "```hcl" if e.id.startswith(("split", "first")) else "```", e.code, "```", ""]
    titles = {"before": "Before the window (moves none of the listed traffic)", "window": "In the window", "after": "After the window (moves none of the listed traffic)", "any": "Steps"}
    last = None
    for n, (moment, name) in enumerate(zip(chosen.moments, phase, strict=True), 1):
        c = m.changes[m.bit[moment.id]]
        if name != last:
            out += ["", f"## {titles[name]}", ""]
            last = name
        out += [""] * bool(out[-1]) + [f"### {n}. {c.address}: {c.action}" if c.action != "by hand" else f"### {n}. {c.address}", ""]
        if c.note:
            out.append(f"- Note: {c.note}.")
        if w := why.get(moment.id):
            out.append(f"- Not before: {_step_name(m, w['after'])}. " + (f"Sooner, {w['flow']} would be down. " if w["flow"] else "") + f"{w['why']}.")
        out += [f"- NOT CHECKED: {c.unchecked}."] if c.unchecked else []
        hurt = [f.name for f, x in zip(m.flows, moment.counted, strict=True) if x]
        after = [f.name for f, t in zip(m.flows, moment.after, strict=True) if not t.up]
        out.append(f"- Down while this runs: {_list(hurt) if hurt else 'nothing'}. Down after it: {_list(after) if after else 'nothing'}.")
        if c.action == "by hand":
            out.append("- Undo: put the setting back by hand.")
        else:
            target = c.address.replace("'", "'\\''")
            ws = f"terraform -chdir={c.workspace}"
            out += ["", "```sh", f"{ws} plan -target='{target}' -out=step{n}.out    # read it: only this step may change", f"{ws} apply step{n}.out", "```", ""]
            if c.no_way_back:
                out.append(f"- **No way back:** {c.no_way_back}.")
            elif c.action == "create":
                out.append(f"- Undo: `{ws} destroy -target='{target}'`")
            else:
                out.append("- Undo: check out the previous commit, then plan and apply with the same `-target`.")
        if tunnel := _tunnel_check(m, c):
            out.append(f"- Wait for the tunnel: `{tunnel}`")
    out += ["", "## Test after every step in the window", "", "```powershell", *(_check(f) for f in m.flows), "```", ""]
    out += ["## Close", "", "Run a full `terraform plan` in each workspace. Each must show no changes: `-target` can leave something out.", ""]
    return "\n".join(out)


def _step_name(m, change_id):
    return m.changes[m.bit[change_id]].address


def _tunnel_check(m, c):
    r = m.world.resources.get(c.id)
    if not r or not r.after or c.action not in ("create", "replace"):
        return None
    if c.type == "azurerm_virtual_network_gateway_connection":
        return f"az network vpn-connection show -g {r.after.get('resource_group_name')} -n {r.after.get('name')} --query connectionStatus"
    return None
