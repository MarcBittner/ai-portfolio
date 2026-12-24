"""The commands for tonight, and the message for the control room, written from the rehearsed plan."""

import math
import shlex


def short(key):
    return key.split("/")[-1]


def describe(o):
    kind = o["op"]
    if kind == "scale":
        return f"Stop {short(o['id'])}" if o["to"] == 0 else f"Run {o['to']} copies of {short(o['id'])}"
    if kind == "budget":
        return f"Budget {short(o['name'])}: one may be down"
    if kind == "new_budget":
        return f"New budget for {short(o['id'])}: {o['min_available']} must stay up"
    if kind == "repair":
        return f"{short(o['pod'])} is Ready"
    if kind == "delete_pod":
        return f"Delete {short(o['pod'])}"
    if kind == "agree":
        return f"{o['minutes']:g} min agreed for {short(o['id'])}"
    return f"{o['node']} before {o['before']}"


def commands(site, ops):
    """(before, after): what to run ahead of the window and how to put it back."""
    before, after = [], []
    for o in ops:
        kind = o["op"]
        ns, _, name = (o.get("id") or o.get("name") or o.get("pod") or "/").partition("/")
        if kind == "scale":
            w = site.workloads[o["id"]]
            before.append(f"kubectl -n {ns} scale {w.kind.lower()}/{name} --replicas={o['to']}")
            after.append(f"kubectl -n {ns} scale {w.kind.lower()}/{name} --replicas={w.replicas}")
        elif kind == "budget":
            spec = site.budgets[o["name"]]["spec"]
            old = [f'"{k}":{_json(spec[k])}' if k in spec else f'"{k}":null' for k in ("minAvailable", "maxUnavailable")]
            patch = f"kubectl -n {ns} patch poddisruptionbudget {name} --type=merge -p"
            before.append(f"""{patch} '{{"spec":{{"minAvailable":null,"maxUnavailable":{o['max_unavailable']}}}}}'""")
            after.append(f"{patch} '{{\"spec\":{{{','.join(old)}}}}}'")
        elif kind == "new_budget":
            before.append(f"kubectl -n {ns} create poddisruptionbudget {name}-window --selector={_selector(site, o['id'])} "
                          f"--min-available={o['min_available']}")
            after.append(f"kubectl -n {ns} delete poddisruptionbudget {name}-window")
        elif kind == "repair":
            before.append(f"kubectl -n {ns} wait --for=condition=Ready pod/{name} --timeout=0   # must pass before you start")
        elif kind == "delete_pod":
            before.append(f"kubectl -n {ns} delete pod {name}")
    return before, after[::-1]


def _json(value):
    return f'"{int(str(value).removesuffix("%"))}%"' if isinstance(value, str) else str(int(value))


def _selector(site, owner):
    rule = site.selector(owner)
    parts = [f"{k}={v}" for k, v in sorted((rule.get("matchLabels") or {}).items())]
    for e in rule.get("matchExpressions") or []:
        key, op, values = e["key"], e["operator"], ",".join(e.get("values") or [])
        parts.append({"In": f"{key} in ({values})", "NotIn": f"{key} notin ({values})", "Exists": key}.get(op, f"!{key}"))
    return shlex.quote(",".join(parts))


def write(case, result, _sim):
    req, clock = case.req, case.clock
    before, after = commands(case.site, case.ops)
    out = ["# Type this step by step. It is not a script: you patch and reboot between the drain and the uncordon.",
           f"# Patch window {req.start} to {req.end}. {req.reserve_min:g} min kept free to get a node back.",
           f"# Latest finish: {clock(case.limit)}."]
    if result["held"]:
        out.append(f"# Not tonight: {', '.join(result['held'])}.")
    if case.lost:
        out.append(f"# Down: {', '.join(case.lost)}.")
    agreed = [describe(o) for o in case.ops if o["op"] == "agree"]
    if agreed:
        out.append(f"# Needs a yes from the control room: {'; '.join(agreed)}.")
    if before and not req.progress:
        out += ["", "# Before the window", *before]
    n = 0
    for s in result["plan"]:
        if s["done"]:
            continue
        n += 1
        out += ["", f"# {n}. {s['node']}: start {clock(s['start'])}, back about {clock(s['back'])}. Do not start after {clock(s['latest'])}.",
                f"kubectl drain {s['node']} --ignore-daemonsets --delete-emptydir-data --timeout={req.timeout_min * 60:g}s",
                f"#    Drain failed? kubectl uncordon {s['node']}, leave the node, go to the next one.",
                "#    Patch and reboot. When the server is up again:",
                f"kubectl wait --for=condition=Ready node/{s['node']} --timeout={req.patch_min * 60:g}s",
                f"kubectl uncordon {s['node']}",
                "kubectl get deploy,sts -A   # go on when no READY count is lower than before this drain"]
    if after:
        out += ["", "# After the window", *after]
    return "\n".join(out) + "\n"


def notice(case, result, sim):
    """What the control room will notice, from the plan and not from the rejected rehearsal."""
    clock = case.clock
    lines = [f"Planned maintenance on the site cluster, {case.req.start} to {case.req.end}.", ""]
    if case.lost:
        lines.append(f"Server {', '.join(case.lost)} has not come back after its patch. We are working on it.")
    pauses = []
    for k, series in sorted(sim.series.items()):
        if sim.replicas[k] == 0:
            pauses.append(f"- {short(k)}: off for the whole window.")
        elif sim.opened[k]:
            ends = [t for t, _ in series[1:]] + [sim.t]
            gaps = [(t, e) for (t, c), e in zip(series, ends, strict=True) if c == 0 and e > t]
            if gaps:
                when = " and ".join(f"about {max(1, round((e - t) / 60))} min near {clock(t)}" for t, e in gaps)
                worst = next(s["plan_down"] for s in result["services"] if s["id"] == k)
                more = worst > sum(e - t for t, e in gaps) + 30
                pauses.append(f"- {short(k)}: {when}{f', {math.ceil(worst / 60)} min in total at most' if more else ''}.")
    lines += ["These services pause:", *pauses] if pauses else ["No service is expected to pause."]
    lines += ["", "Everything else keeps running on fewer copies while a server restarts.",
              f"We finish by {clock(result['end'])}. If a server does not come back we stop and tell you."]
    return "\n".join(lines) + "\n"
