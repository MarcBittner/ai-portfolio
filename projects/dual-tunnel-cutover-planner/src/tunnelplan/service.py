"""One package in, one answer out. Nothing is kept between calls."""

import copy

from .findings import apply_fix, collect, weak_offers
from .model import ConfigError
from .network import Network, PackageError
from .planner import Planner
from .runbook import step_text
from .simulate import submitted

__all__ = ["PackageError", "analyze", "bridge", "fix"]


def _network(package):
    ids = [c["id"] for c in package["changes"]]
    if len(set(ids)) != len(ids):
        raise PackageError("two changes share an id")
    return Network(package["devices"], package["changes"], package["settings"])


def _clock(start, minutes):
    h, m = map(int, start.split(":"))
    total = h * 60 + m + minutes
    day = total // 1440
    return f"{total // 60 % 24:02d}{total % 60:02d}Z" + (f" +{day}d" if day else "")


def _offers(weak):
    by = {}
    for w in weak:
        by.setdefault(w["device"], []).append(f"{w['name']} ({', '.join(w['algs'])})")
    return [f"{device} still accepts {' and '.join(names)}" for device, names in by.items()]


def analyze(package):
    net = _network(package)
    cfg = net.settings
    run = package.get("run") or {"done": [], "failed": []}
    done, failed = _check_run(net, run)
    step, window = cfg["step_minutes"], round(cfg["window_hours"] * 60)
    findings = collect(net)
    planner = Planner(net, failed)
    plan, start = planner.search(done)
    used = len(done) + len(failed)
    fits = max(0, min(len(plan.order), window // step - used))

    steps, mask, stop = [], start, planner.stage(start)
    for k, i in enumerate(plan.order):
        mask |= 1 << i
        stage, c = planner.stage(mask), net.changes[i]
        paths = {s: net.site_state(s, stage).usable for s in net.sites}
        steps.append({
            "id": c["id"], "device": c["device"], "part": c.get("part"), "title": c.get("title") or "",
            "layer": net.devices[c["device"]].layer, "clock": _clock(cfg["window_start"], (used + k) * step),
            "at": (used + k) * step, "paths": paths,
            "dark": [s for s, n in paths.items() if not n and planner.full[s]],
            "reduced": [s for s, n in paths.items() if 0 < n < planner.full[s]],
            **step_text(net, c, planner.stage(mask & ~(1 << i)), stage)})
        if k < fits:
            stop = stage
    sim = submitted(net, step, window)
    for p in sim["pastes"]:
        p["clock"] = _clock(cfg["window_start"], p["at"])
    for lane in sim["lanes"]:
        for s in lane["segments"]:
            s["clock"] = _clock(cfg["window_start"], s["from"])
    held = [{"id": net.changes[i]["id"], "device": net.changes[i]["device"], "part": net.changes[i].get("part"),
             "why": why} for i, why in plan.held]
    result = {
        "findings": findings, "submitted": sim, "window": window, "window_end": _clock(cfg["window_start"], window),
        "sites": [{"site": s, "full": planner.full[s], "need": planner.need[s]} for s in net.sites],
        "devices": [{"name": d.name, "vendor": d.views[0].vendor} for d in net.devices.values()],
        "plan": {"status": plan.status, "steps": steps, "held": held, "fits": fits, "explored": plan.explored,
                 "gap": _offers(weak_offers(net, stop)),
                 "bridged": any(c.get("part") for c in net.changes)},
        "tunnels": _tunnels(net), "final": {"weak": weak_offers(net, net.end())}, "notes": net.notes,
    }
    result["verdict"] = _verdict(result)
    return result


def _check_run(net, run):
    known = {c["id"] for c in net.changes}
    for i in run["done"] + run["failed"]:
        if i not in known:
            raise PackageError(f"step {i} is not in the package")
    if set(run["done"]) & set(run["failed"]) or len(set(run["done"])) != len(run["done"]):
        raise PackageError("a step is marked twice")
    seen = {}
    for c in net.changes:
        if c["id"] in run["done"] and seen.get(c["device"]) is False:
            raise PackageError(f"{c['id']} cannot be done before the earlier change on {c['device']}")
        seen[c["device"]] = c["id"] in run["done"]
    return run["done"], run["failed"]


def _tunnels(net):
    rows = []
    for s in net.sites:
        before = {(p.link.dev.name, p.link.tun): p for p in net.site_state(s, net.start()).paths}
        for p in net.site_state(s, net.end()).paths:
            old, row = before.get((p.link.dev.name, p.link.tun)), {"site": s, "hub": p.hub}
            for name, x in (("before", old), ("after", p)):
                outer, inner = (x.agreed_outer, x.agreed_inner) if x else (None, None)
                row[name] = {"outer": _suite(outer), "inner": _suite(inner), "room": x.room if x else None,
                             "ok": bool(x and x.usable)}
            t = net.view(p.link.dev, net.end()).tunnels[p.link.tun]
            row["mtu"] = t.mtu
            rows.append(row)
    return rows


def _suite(a):
    if a is None or not a.comes_up:
        return "no agreement"
    return f"IKE {a.ike}; ESP {a.esp.label()}"


def _dark(r):
    """Sites that lose their last path. One that had none to begin with is a finding, not an outage."""
    had = {s["site"] for s in r["sites"] if s["full"]}
    dark = [(g["from"], g["clock"], x["site"]) for x in r["submitted"]["lanes"]
            for g in x["segments"] if g["paths"] == 0 and x["site"] in had]
    return len({site for _, _, site in dark}), min(dark, default=None)


def _verdict(r):
    stops = [f for f in r["findings"] if f["severity"] == "stop"]
    p = r["plan"]
    dark, first = _dark(r)
    locked = [x for x in r["submitted"]["pastes"] if not x["applied"]]
    if stops:
        if dark:
            text = (f"In the submitted order {dark} of {len(r['sites'])} sites {'go' if dark > 1 else 'goes'} dark, "
                    f"{first[2]} first, by {first[1]}. "
                    "The old keys last until they expire, so the paste itself looks fine.")
            if locked:
                text += (f" {len(locked)} of {len(r['submitted']['pastes'])} pastes can then no longer be made, "
                         "because the way in was the tunnel.")
        else:
            text = "The package has faults that no order can cure."
        return {"call": "HOLD", "text": text}
    if p["status"] == "complete":
        n, fits = len(p["steps"]), p["fits"]
        touched = {s for x in p["steps"] for s in x["dark"]}
        lost = sorted(s["site"] for s in r["sites"] if not s["full"])
        rest = "every other site keeps a path"
        if touched:
            text = f"{', '.join(sorted(touched))} {'goes' if len(touched) == 1 else 'go'} dark on purpose; {rest}. "
        elif lost:
            text = f"No step takes a site down: {rest}. "
        else:
            text = "Every site keeps a path at every step. "
        if lost:
            text += f"{', '.join(lost)} had no path to begin with. "
        if fits == n:
            return {"call": "GO", "text": text + f"All {n} steps fit the window."}
        if not fits:
            return {"call": "HOLD", "text": "The window has no room for another step."}
        return {"call": f"GO, STOP AFTER STEP {fits}", "text": text +
                f"{fits} of {n} steps fit the window. It is safe to stop there; the rest wait for the next one."}
    if p["status"] == "partial":
        n, held = len(p["steps"]), len(p["held"])
        return {"call": "CARRY ON WITH LESS", "text": f"{n} {'step is' if n == 1 else 'steps are'} still safe. " +
                (f"{held} are withheld: the failed one and what depends on it." if held > 1 else
                 "Only the failed one is withheld.")}
    if p["status"] == "unproven":
        return {"call": "NOT PROVEN", "text": f"The search stopped after {p['explored']} states without a full order. "
                f"The {len(p['steps'])} steps below are safe. Split the package by layer or region to settle the rest."}
    return {"call": "NO SAFE ORDER", "text": f"All {p['explored']} safe states were tried. {len(p['steps'])} of "
            f"{len(p['steps']) + len(p['held'])} changes can go in; each of the rest breaks a site."
            + ("" if p["bridged"] else " Next: let the hubs accept both suites for a while.")}


def fix(package, ids):
    package = copy.deepcopy(package)
    package.pop("run", None)
    for fid in ids:
        net = _network(package)
        if not any(f["id"] == fid and f["fix"] for f in collect(net)):
            raise PackageError(f"{fid} has no automatic fix")
        apply_fix(net, package["changes"], fid)
    return package


def bridge(package):
    """Give every hub a first step that accepts both suites and a last one that retires the old suite."""
    package = copy.deepcopy(package)
    package.pop("run", None)
    net = _network(package)
    seen, changes, retire = {}, [], []
    for c in package["changes"]:
        d = net.devices[c["device"]]
        before = d.configs[seen.get(d.name, 0)]
        seen[d.name] = seen.get(d.name, 0) + 1
        if not d.hub or c.get("part"):
            changes.append(c)
            continue
        try:
            add, drop = d.reader.bridge(before, c["text"])
        except ConfigError as e:
            raise PackageError(f"{c['id']} {d.name}: {e}") from e
        if not drop.strip():
            changes.append(c)
            continue
        changes.append({**c, "id": c["id"] + "a", "part": "add", "title": "Accept both suites", "text": add})
        retire.append({**c, "id": c["id"] + "b", "part": "retire", "title": "Retire the old suite", "text": drop})
    if not retire:
        raise PackageError("no hub change removes a suite, so there is nothing to bridge")
    package["changes"] = changes + retire
    return package

