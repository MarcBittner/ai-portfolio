"""Turn a simulated patch day into problems, choices and edits."""

import datetime as dt
import re
from dataclasses import replace

import hcl2
import yaml

from . import sim
from .files import STEP, PlanError, load

# Text edits --------------------------------------------------------------------------------------


def _find(node, path):
    for part in path:
        if isinstance(node, yaml.MappingNode):
            node = next((v for k, v in node.value if k.value == str(part)), None)
        elif isinstance(node, yaml.SequenceNode) and isinstance(part, int) and part < len(node.value):
            node = node.value[part]
        else:
            return None
    return node


def yaml_put(text, path, value, match=None):
    """Replace one value in place, or add the last key of `path` to a block mapping that exists."""
    for doc in yaml.compose_all(text, Loader=yaml.BaseLoader):
        if match and any((_find(doc, p) is None or _find(doc, p).value != v) for p, v in match):
            continue
        node = _find(doc, path)
        if isinstance(node, yaml.ScalarNode):
            return text[: node.start_mark.index] + value + text[node.end_mark.index:]
        parent = _find(doc, path[:-1])
        if node is None and isinstance(parent, yaml.MappingNode) and parent.value and not parent.flow_style:
            at = parent.value[0][0].start_mark
            return text[: at.index] + f"{path[-1]}: {value}\n" + " " * at.column + text[at.index:]
    raise PlanError(f"`{'.'.join(map(str, path))}` could not be changed safely. Change it by hand.")


def _tf_lines(text, kind, nested=None):
    raw = hcl2.loads(text + "\n", with_meta=True)
    block = next(b for r in raw["resource"] for t, named in r.items() if t == kind for b in named.values())
    if nested:
        inner = block.get(nested)
        block = inner[0] if inner else None
    return (block["__start_line__"], block["__end_line__"]) if block else None


def tf_put(text, kind, nested, attr, value):
    rows = text.split("\n")
    span = _tf_lines(text, kind, nested)
    if span is None:
        start, end = _tf_lines(text, kind)
        rows[end - 1:end - 1] = [f"  {nested} {{", f"    {attr} = {value}", "  }"]
        return "\n".join(rows)
    start, end = span
    depth = 0
    for i in range(start, end - 1):
        m = re.match(rf"(\s*{attr}\s*=\s*)([^#]*?)(\s*(?:#.*)?)$", rows[i])
        if m and depth == 0:
            rows[i] = m[1] + value + m[3]
            return "\n".join(rows)
        depth += rows[i].count("{") - rows[i].count("}")
    if start == end:
        raise PlanError(f"cluster.tf: the block with `{attr}` is on one line. Change it by hand.")
    pad = "    " if nested else "  "
    rows.insert(end - 1, f"{pad}{attr} = {value}")
    return "\n".join(rows)


# Fixes -------------------------------------------------------------------------------------------

def _stamp(plan, minute):
    return plan.clock(minute).strftime("%Y-%m-%d %H:%M")


def _put_release(files, path, value):
    return {**files, "release": yaml_put(files["release"], path, value)}


def _retire(plan, files):
    return _put_release(files, ["retireOldFleet", "at"], _stamp(plan, sim.earliest_retirement(plan)))


def _how(plan, files):
    return _put_release(files, ["retireOldFleet", "how"], "scale-to-zero")


def _nodes(plan, files):
    r = sim.simulate(plan)
    n = min(sim.nodes_needed(plan, r), r["by_quota"])
    return {**files, "cluster": tf_put(files["cluster"], POOL, None, "max_count", str(n))}


def _quota(plan, files):
    """The limit that holds every server and spare, and a node pool that may use it."""
    n = sim.nodes_needed(plan, sim.simulate(plan))
    out = {**files, "cluster": tf_put(files["cluster"], POOL, None, "max_count", str(max(n, plan.max_nodes)))}
    limit = max(plan.vcpu_limit, n * plan.cores + plan.vcpu_others)
    return _put_release(out, ["azure", "vcpuLimit"], str(limit))


def switching_at_shortage(plan, result):
    """Platforms whose switch, plus the matches it leaves running, overlaps with players waiting."""
    short = [r["t"] for r in result["rows"] if r["waiting"]]
    if not short:
        return []
    return [i for i, p in enumerate(plan.platforms)
            if p.live <= short[-1] and p.live + p.within + plan.match_minutes >= short[0] and p.live >= 0]


def _move(plan, files):
    """The next full hour at which the same platforms can switch and everyone finds a server."""
    movers = switching_at_shortage(plan, sim.simulate(plan))
    if not movers:
        raise PlanError("No store date falls into the shortage, so moving one does not help.")
    base = max(plan.platforms[i].live for i in movers)
    for hours in range(1, 25):
        minute = base + hours * 60
        if minute > plan.minutes - 60:
            break
        if any(a <= minute < b for a, b in plan.maintenance):
            continue
        stores = [replace(p, live=minute) if i in movers else p for i, p in enumerate(plan.platforms)]
        moved = replace(plan, platforms=stores)
        late = plan.retire_at is not None and plan.retire_at < sim.earliest_retirement(moved)
        if late:
            moved = replace(moved, retire_at=sim.earliest_retirement(moved))
        if not any(r["waiting"] for r in sim.simulate(moved)["rows"]):
            out = files
            for i in movers:
                out = _put_release(out, ["platforms", i, "live"], _stamp(plan, minute))
            return _retire(moved, out) if late else out
    raise PlanError("No hour inside this window has room for the switch.")


def _spares(plan, files):
    out = files["fleets"]
    for f in (plan.old, plan.new):
        who = [(["kind"], "FleetAutoscaler"), (["spec", "fleetName"], f.name)]
        for key in ("bufferSize", "minReplicas"):
            out = yaml_put(out, ["spec", "policy", "buffer", key], "20", who)
    return {**files, "fleets": out}


def _evict(plan, files):
    out = files["fleets"]
    for f in (plan.old, plan.new):
        if f.evictable:
            out = yaml_put(out, ["spec", "template", "spec", "eviction", "safe"], "Never",
                           [(["kind"], "Fleet"), (["metadata", "name"], f.name)])
    return {**files, "fleets": out}


def _drain(plan, files):
    return {**files, "cluster": tf_put(files["cluster"], POOL, "upgrade_settings", "drain_timeout_in_minutes",
                                       str(min(1440, plan.match_minutes + 15)))}


def _pause(plan, files):
    """Keep node image updates out of the whole window."""
    rows = files["cluster"].split("\n")
    span = _tf_lines(files["cluster"], CLUSTER, "maintenance_window_node_os")
    if span is None or span[0] == span[1]:
        raise PlanError("cluster.tf: the node update window could not be changed safely. Change it by hand.")
    a = (plan.start - dt.timedelta(hours=24)).strftime("%Y-%m-%dT%H:%M:%SZ")
    b = plan.clock(plan.minutes).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows[span[1] - 1:span[1] - 1] = ["    not_allowed {", f'      start = "{a}"', f'      end   = "{b}"', "    }"]
    return {**files, "cluster": "\n".join(rows)}


def _fleet_max(plan, files):
    out = files["fleets"]
    for f, key in ((plan.old, "old"), (plan.new, "new")):
        free = replace(plan, **{key: replace(f, high=10**6, low=0)})
        need = max(r["want"] for r in sim.simulate(free)["rows"])
        if f.high < need:
            try:
                out = yaml_put(out, ["spec", "policy", "buffer", "maxReplicas"], str(need),
                               [(["kind"], "FleetAutoscaler"), (["spec", "fleetName"], f.name)])
            except PlanError:
                raise PlanError(f"{f.name} has no FleetAutoscaler. Raise its replicas by hand or add one.") from None
    return {**files, "fleets": out}


POOL, CLUSTER = "azurerm_kubernetes_cluster_node_pool", "azurerm_kubernetes_cluster"
FIXES = {
    "retire": _retire, "how": _how, "nodes": _nodes, "quota": _quota, "move": _move, "spares": _spares,
    "evict": _evict, "drain": _drain, "pause": _pause, "fleet-max": _fleet_max,
}


# Report ------------------------------------------------------------------------------------------

def _span(rows, key):
    hit = [r for r in rows if r[key]]
    if not hit:
        return None
    worst = max(hit, key=lambda r: r[key])
    return {"from": hit[0]["t"], "to": hit[-1]["t"] + STEP, "peak": worst[key], "at": worst["t"], "minutes": len(hit) * STEP}


def _day(plan, minute):
    return plan.clock(minute).strftime("%a %H:%M")


def _label(plan, fix, after):
    """Button text with the value the edit would write."""
    if fix == "retire":
        return f"Keep the old servers until {_day(plan, after.retire_at)}"
    if fix == "nodes":
        return f"Raise the node limit to {after.max_nodes}"
    if fix == "quota":
        return f"Plan with {after.vcpu_limit:,} vCPU from Azure"
    if fix == "move":
        moved = [(a.name, b.live) for a, b in zip(plan.platforms, after.platforms, strict=True) if a.live != b.live]
        return f"Move {' and '.join(n for n, _ in moved)} to {_day(plan, moved[0][1])}"
    if fix == "drain":
        return f"Wait {after.drain_minutes} minutes for matches to end"
    return {"how": "Scale to zero instead of deleting", "spares": "Cut the spare servers to 20 per build",
            "evict": "Protect running matches from eviction", "pause": "Pause node updates for this window",
            "fleet-max": "Raise the fleet limit"}[fix]


def _try(plan, files, fix):
    try:
        out = FIXES[fix](plan, files)
        if out == files:
            return None
        after = load(out, plan.terraform if out["cluster"] == files["cluster"] else None)
        return out, after, _label(plan, fix, after)
    except PlanError:
        return None


def summary(plan, result):
    rows = result["rows"]
    both = sum(STEP for r in rows if r["old"] and r["new"])
    return {
        "locked": _span(rows, "locked"), "waiting": _span(rows, "waiting"), "cut": result["cut"],
        "peak_nodes": max(r["nodes"] for r in rows), "both_minutes": both if not plan.compatible else 0,
        "cost": round(sum(r["nodes"] for r in rows) * STEP / 60 * plan.node_price),
        "per_node": result["per_node"], "limited_by": result["limited_by"], "slots": result["slots"],
        "by_quota": result["by_quota"], "nodes_max": result["nodes_max"],
    }


def _problems(plan, s, result):
    out = []
    if s["locked"]:
        x = s["locked"]
        last = max(plan.platforms, key=lambda p: p.live + p.within)
        names = [p.name for p in plan.platforms if p.live + p.within > plan.retire_at]
        out.append({
            "id": "locked", "players": x["peak"], "title": f"{x['peak']:,} players have no server to join",
            "why": f"The old servers go at {_day(plan, plan.retire_at)}. {', '.join(names)} "
                   f"{'still has' if len(names) == 1 else 'still have'} players on build {plan.old_version} until "
                   f"{_day(plan, last.live + last.within)}, and that client cannot talk to build {plan.new_version}.",
            "from": x["from"], "to": x["to"], "fixes": ["retire"]})
    if s["waiting"]:
        x = s["waiting"]
        row = next(r for r in result["rows"] if r["t"] == x["at"])
        need = row["old"] + row["new"]
        if need > result["slots"]:
            why = (f"At {_day(plan, x['at'])} matches need {need:,} servers: {row['old']:,} old and {row['new']:,} new. "
                   f"{result['nodes_max']} nodes with {result['per_node']} servers each hold {result['slots']:,}.")
            fixes = ["move", "quota"]
        else:
            why = f"At {_day(plan, x['at'])} a fleet has reached its own maximum number of servers."
            fixes = ["fleet-max"]
        out.append({"id": "waiting", "players": x["peak"], "title": f"{x['peak']:,} players wait for a free server",
                    "why": why, "from": x["from"], "to": x["to"], "fixes": fixes})
    for c in s["cut"]:
        if c["kind"] == "delete":
            out.append({"id": "delete", "players": c["players"], "title": f"{c['players']:,} players are thrown out of a match",
                        "why": f"At {_day(plan, c['at'])} the old Fleet is deleted. That removes its servers with the matches on them. "
                               "Scaling to zero leaves a server alone until its match has ended.",
                        "from": c["at"], "to": c["at"], "fixes": ["how"]})
        elif c["kind"] == "evicted":
            out.append({"id": f"evicted-{c['at']}", "players": c["players"],
                        "title": f"Up to {c['players']:,} players are thrown out of a match",
                        "why": f"Node updates start at {_day(plan, c['at'])}. The fleets allow eviction and give a server "
                               f"{_grace(plan)} to stop, but a match lasts up to {plan.match_minutes} minutes.",
                        "from": c["at"], "to": c["until"], "fixes": ["evict", "pause"]})
        elif c["kind"] == "no-surge":
            out.append({"id": f"no-surge-{c['at']}", "players": 0, "title": "The node update has no room for its extra nodes",
                        "why": f"Azure adds {c['surge']} new nodes before it empties old ones. At {_day(plan, c['at'])} {c['nodes']} nodes "
                               f"run, and the vCPU limit allows {result['by_quota']}.",
                        "from": c["at"], "to": c["until"], "fixes": ["pause"]})
        elif c["kind"] == "overrun":
            out.append({"id": f"overrun-{c['at']}", "players": 0, "title": "The node update does not fit into its window",
                        "why": f"Azure replaces {c['nodes']} nodes {c['surge']} at a time and waits up to {plan.match_minutes} minutes for "
                               f"matches each time. That is up to {c['minutes'] / 60:g} hours. The window ends at {_day(plan, c['until'])}.",
                        "from": c["at"], "to": c["until"], "fixes": ["pause"]})
        else:
            out.append({"id": f"stalled-{c['at']}", "players": 0, "title": "The node update stops half way",
                        "why": f"Matches are protected, so a node is only free after up to {plan.match_minutes} minutes. Azure gives up "
                               f"after {plan.drain_minutes}. The update then fails and leaves two node images in the pool.",
                        "from": c["at"], "to": c["until"], "fixes": ["pause", "drain"]})
    return out


def _grace(plan):
    g = min(f.grace_minutes for f in (plan.old, plan.new) if f.evictable)
    return f"{round(g * 60)} seconds" if g < 2 else f"{g:g} minutes"


OPTIONS = ("nodes", "move", "quota", "spares")
NEEDS = {"nodes": "You, in Terraform", "move": "The producer and the platform holders", "quota": "Azure support, ahead of time",
         "spares": "You, in the fleet file"}


def _options(s, attempt):
    """Every way out of a shortage, each one simulated."""
    if not s["waiting"]:
        return []
    out = [{"fix": None, "label": "Leave it as it is", "needs": "", **_numbers(s)}]
    for fix in OPTIONS:
        done = attempt(fix)
        if done:
            after = summary(done[1], sim.simulate(done[1]))
            out.append({"fix": fix, "label": done[2], "needs": NEEDS[fix], **_numbers(after)})
    return out


def _numbers(s):
    return {"waiting": s["waiting"]["peak"] if s["waiting"] else 0, "nodes": s["peak_nodes"], "cost": s["cost"],
            "both_minutes": s["both_minutes"]}


def report(files):
    plan = load(files)
    result = sim.simulate(plan)
    s = summary(plan, result)
    problems = sorted(_problems(plan, s, result), key=lambda p: -p["players"])
    tried = {}

    def attempt(fix):
        if fix not in tried:
            tried[fix] = _try(plan, files, fix)
        return tried[fix]

    for p in problems:
        # A longer wait is only offered where the update then fits into its window.
        p["fixes"] = [{"id": f, "label": attempt(f)[2]} for f in p["fixes"]
                      if attempt(f) and not (f == "drain" and sim.simulate(attempt(f)[1])["cut"])]
    thin = [r for r in result["rows"] if r["spare"] < 20 and not r["waiting"]]
    return {
        "patch": plan.patch, "start": plan.start.isoformat() + "Z", "minutes": plan.minutes, "step": STEP,
        "old": plan.old_version, "new": plan.new_version, "compatible": plan.compatible, "match_minutes": plan.match_minutes,
        "platforms": [{"name": p.name, "live": p.live, "done": p.live + p.within} for p in plan.platforms],
        "retire_at": plan.retire_at, "safe_retire": sim.earliest_retirement(plan), "maintenance": plan.maintenance,
        "rows": result["rows"], "summary": s, "problems": problems, "options": _options(s, attempt),
        "thin_minutes": len(thin) * STEP, "rush": sim.rush(plan, result), "go": not problems,
    }


def apply(files, fix):
    if fix not in FIXES:
        raise PlanError("This change does not exist.")
    plan = load(files)
    out = FIXES[fix](plan, files)
    if out == files:
        raise PlanError("This is already in the plan. Nothing was changed.")
    return {"files": out, "applied": _label(plan, fix, load(out)), "report": report(out)}


# Run sheet ---------------------------------------------------------------------------------------

def run_sheet(files):
    plan = load(files)
    result = sim.simulate(plan)
    s = summary(plan, result)
    problems = _problems(plan, s, result)
    ns = plan.old.namespace
    old, new, need = plan.old, plan.new, sim.nodes_needed(plan, result)
    first = min(p.live for p in plan.platforms)
    lines = [f"RUN SHEET, patch {plan.patch}. All times UTC.", "",
             "Decision: " + ("GO" if not problems else "HOLD, open problems below"), ""]
    lines += [f"  OPEN: {p['title']}. {p['why']}" for p in problems] + ([""] if problems else [])
    lines += ["Before the first store goes live",
              f"  1. Check the vCPU limit is {plan.vcpu_limit} or more:  az vm list-usage --location <region> -o table",
              "  2. Apply cluster.tf and fleets.yaml from this plan:  terraform apply && kubectl apply -f fleets.yaml",
              f"  3. With all their spare servers the fleets ask for {need} nodes at the peak. The pool may grow to {result['nodes_max']}."
              + (" Some spare servers will stay Pending." if need > result["nodes_max"] else ""),
              f"  4. New servers are ready:  kubectl get fleet {new.name} -n {ns}", "", "Timeline"]
    events = [(p.live, f"{p.name} store goes live. Old clients are refused from {_day(plan, p.live + p.within)}.") for p in plan.platforms]
    events += [(a, f"Node image updates may start and run until {_day(plan, b)}.") for a, b in plan.maintenance]
    events.append((first - 30, f"Last check: {new.name} shows Ready servers, dashboards open, support told."))
    events += _warm_up(plan, files, result)
    if plan.retire_at is not None:
        # The autoscaler would bring the fleet back to minReplicas, so it goes first.
        if plan.retire_how == "delete":
            events.append((plan.retire_at, f"Remove the old build:  kubectl delete fleet {old.name} -n {ns}"))
        else:
            scaler = _scaler(files, old)
            stop = ((f"kubectl delete fleetautoscaler {scaler} -n {ns} && " if scaler else "") +
                    f"kubectl scale fleet {old.name} -n {ns} --replicas=0")
            events.append((plan.retire_at, f"Stop new matches on the old build:  {stop}"))
            look = f"kubectl get gs -n {ns} -l agones.dev/fleet={old.name}"
            events.append((plan.retire_at + plan.match_minutes,
                           f"The last old match has ended. When no server is Allocated, delete the fleet:  {look}"))
    lines += [f"  {_day(plan, t)}  {text}" for t, text in sorted(events)]
    lines += ["", "Turning back", f"  Until {_day(plan, first)} nothing has changed for players: stop here if the new servers are not ready."]
    lines.append("  After that, players on the new client cannot return to the old servers. A repair has to be a new server build that "
                 "speaks the new protocol." if not plan.compatible else
                 "  Both builds speak the same protocol, so matchmaking can be pointed back at the old fleet while it still runs.")
    return {"text": "\n".join(lines) + "\n", "go": not problems}


def _warm_up(plan, files, result):
    """Start the servers for the largest jump an hour early, because new nodes take minutes to start."""
    x = sim.rush(plan, result)
    if not x:
        return []

    def patch(fleet, key, value):
        return (f"kubectl patch fleetautoscaler {_scaler(files, fleet)} -n {fleet.namespace} --type merge "
                f"-p '{{\"spec\":{{\"policy\":{{\"buffer\":{{\"{key}\":{value}}}}}}}}}'")

    out, room = [], result["slots"] - x["old"] - x["need"]
    if _scaler(files, plan.old) and isinstance(plan.old.buffer, int) and 1 <= room < plan.old.buffer:
        out.append((x["at"] - 60, f"1. Cut the spare old servers to make room:  {patch(plan.old, 'bufferSize', room)}"))
    how = patch(plan.new, "minReplicas", x["need"]) if _scaler(files, plan.new) else (
        f"kubectl scale fleet {plan.new.name} -n {plan.new.namespace} --replicas={x['need']}")
    text = f"{len(out) + 1}. Have {x['need']:,} new servers ready by {_day(plan, x['at'])}, not {x['ready']:,}:  {how}"
    out.append((x["at"] - 60, text))
    return out


def _scaler(files, fleet):
    for d in yaml.load_all(files["fleets"], Loader=yaml.BaseLoader):
        if isinstance(d, dict) and d.get("kind") == "FleetAutoscaler" and d["spec"].get("fleetName") == fleet.name:
            return d["metadata"]["name"]
    return None
