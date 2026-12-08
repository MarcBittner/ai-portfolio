"""Blast-radius model and verdict for a change request. Pure code: no model decides anything here."""

from __future__ import annotations

from . import fabric as fb

KINDS = {
    "replace_optic": "Replace a transceiver on one link",
    "upgrade_nos": "Upgrade the network OS (drain, install, verify, undrain)",
    "replace_hardware": "Replace a switch (drain, swap, restore config from Git)",
    "add_leaf": "Scale out: add leaf switches to every spine",
}
DEFAULT_MINUTES = {"replace_optic": 20, "upgrade_nos": 60, "replace_hardware": 120, "add_leaf": 90}
RANK = {"none": 0, "tight": 1, "congested": 2, "down": 3}
APPROVE, CONDITIONAL, REJECT = "APPROVE", "APPROVE WITH CONDITIONS", "REJECT"

SEEDED = [
    {"id": "CR-101", "kind": "replace_optic", "targets": ["leaf1-spine2"], "start": "14:00", "expect": APPROVE,
     "title": "Replace failing 400G transceiver on leaf1 to spine2"},
    {"id": "CR-102", "kind": "upgrade_nos", "targets": ["spine1"], "start": "14:00", "expect": REJECT,
     "title": "Upgrade spine1 EOS during the afternoon"},
    {"id": "CR-103", "kind": "upgrade_nos", "targets": ["spine1"], "start": "03:30", "expect": CONDITIONAL,
     "title": "Upgrade spine1 EOS in the quiet window"},
    {"id": "CR-104", "kind": "upgrade_nos", "targets": ["spine1", "spine2"], "start": "03:30", "expect": REJECT,
     "title": "Upgrade spine1 and spine2 at the same time"},
    {"id": "CR-105", "kind": "replace_hardware", "targets": ["leaf5"], "start": "10:00", "expect": REJECT,
     "title": "Replace the single-homed HPC leaf5 mid-morning"},
    {"id": "CR-106", "kind": "replace_hardware", "targets": ["leaf5"], "start": "01:00", "expect": CONDITIONAL,
     "title": "Replace leaf5 in the HPC quiet window"},
    {"id": "CR-107", "kind": "replace_hardware", "targets": ["leaf4"], "start": "04:00", "expect": REJECT,
     "title": "Replace leaf4 while its serving pair leaf3 is already busy"},
    {"id": "CR-108", "kind": "add_leaf", "targets": ["leaf7"], "start": "14:00", "expect": CONDITIONAL,
     "title": "Add leaf7 for a new GPU pod"},
    {"id": "CR-109", "kind": "add_leaf", "targets": ["leaf7", "leaf8"], "start": "14:00", "expect": REJECT,
     "title": "Add leaf7 and leaf8 in one change"},
    {"id": "CR-110", "kind": "replace_hardware", "targets": ["leaf2"], "start": "03:00", "expect": CONDITIONAL,
     "title": "Replace leaf2 of the pretraining pair"},
]


class ChangeError(ValueError):
    pass


def validate(ch: dict) -> dict:
    kind, targets = ch.get("kind"), list(ch.get("targets") or [])
    if kind not in KINDS:
        raise ChangeError(f"unknown change kind `{kind}`")
    if not targets or len(targets) > 4:
        raise ChangeError("a change needs between 1 and 4 targets")
    if kind == "replace_optic" and (len(targets) != 1 or targets[0] not in fb.LINKS):
        raise ChangeError("replace_optic takes exactly one link id such as `leaf1-spine2`")
    if kind in ("upgrade_nos", "replace_hardware") and any(t not in fb.DEVICES for t in targets):
        raise ChangeError(f"unknown device in {targets}")
    if kind == "add_leaf" and any(t in fb.DEVICES or not t.startswith("leaf") for t in targets):
        raise ChangeError("add_leaf takes new leaf names such as `leaf7`")
    try:
        start = fb.hm(str(ch.get("start", "")))
    except ValueError as exc:
        raise ChangeError("start must look like 03:30 (UTC)") from exc
    if not 0 <= start < 1440:
        raise ChangeError("start must be within one day (UTC)")
    return {"id": str(ch.get("id") or "CR-custom")[:20], "kind": kind, "targets": targets, "start": fb.fmt(start),
            "title": str(ch.get("title") or KINDS[kind])[:120]}


def _fabric_state(down_dev: set[str], down_links: set[str]) -> dict:
    leaves = {}
    for lf in fb.LEAVES:
        if lf in down_dev:
            continue
        live = [s for s in fb.SPINES if s not in down_dev and fb.link_id(lf, s) not in down_links]
        demand = sum(fb.DEMAND[lf].values())
        pair = fb.PAIRS.get(lf)
        if pair in down_dev:
            demand += sum(fb.DEMAND[pair].values())
        cap = fb.LINK_GBPS * len(live)
        leaves[lf] = {"live_links": len(live), "cap": cap, "demand": demand, "util": demand / cap if cap else None}
    tenants = {}
    for t in fb.TENANTS:
        worst, util, touched = "none", 0.0, False
        for lf in fb.tenant_leaves(t):
            if lf in down_dev:
                pair = fb.PAIRS.get(lf)
                touched = True
                if pair is None or pair in down_dev:
                    worst = "down"
                continue
            st = leaves[lf]
            touched = touched or st["live_links"] < len(fb.SPINES) or fb.PAIRS.get(lf) in down_dev
            cls = "down" if st["util"] is None else "congested" if st["util"] > 1 else "tight" if st["util"] > fb.HEADROOM_OK else "none"
            util = max(util, st["util"] or 0)
            worst = max(worst, cls, key=RANK.get)
        tenants[t] = {"impact": worst, "util": round(util, 3), "touched": touched}
    return {"leaves": leaves, "tenants": tenants}


def _scope(ch: dict) -> tuple[set[str], set[str]]:
    if ch["kind"] == "replace_optic":
        return set(), set(ch["targets"])
    if ch["kind"] == "add_leaf":
        return set(), set()
    return set(ch["targets"]), set()


def lost_links(ch: dict) -> list[str]:
    down_dev, down_links = _scope(ch)
    return sorted(i for i, lk in fb.LINKS.items() if i in down_links or lk["leaf"] in down_dev or lk["spine"] in down_dev)


def minutes(ch: dict, parallel: bool = True) -> int:
    base = DEFAULT_MINUTES[ch["kind"]]
    return base if parallel or ch["kind"] == "replace_optic" else base * len(ch["targets"])


def assess(raw: dict, allow_alternative: bool = True) -> dict:
    ch = validate(raw)
    down_dev, down_links = _scope(ch)
    state = _fabric_state(down_dev, down_links)
    start, dur = fb.hm(ch["start"]), minutes(ch)
    end = start + dur
    reasons, conditions, evidence = [], [], [f"device:{t}" for t in ch["targets"] if t in fb.DEVICES] + [f"link:{i}" for i in down_links]
    window_only = True
    for lf, st in sorted(state["leaves"].items(), key=lambda kv: -(kv[1]["util"] or 9)):
        if st["util"] is not None and st["util"] > 1:
            reasons.append(f"{lf} would carry {st['demand']} Gbps over {st['cap']} Gbps of uplink ({round(st['util'] * 100)}%): oversubscribed")
            evidence.append(f"util:{lf}")
            window_only = False
    for t, ti in state["tenants"].items():
        if ti["impact"] == "none":
            continue
        qs, qe = (fb.hm(x) for x in fb.TENANTS[t]["quiet"])
        evidence.append(f"tenant:{t}")
        if ti["impact"] == "congested":
            continue
        what = "loses service" if ti["impact"] == "down" else f"runs at {round(ti['util'] * 100)}% of uplink"
        inside = qs <= start and end <= qe
        if not inside:
            reasons.append(f"{fb.TENANTS[t]['name']} {what} outside its quiet window {fb.TENANTS[t]['quiet'][0]}-{fb.TENANTS[t]['quiet'][1]} UTC")
        elif ti["impact"] == "down":
            conditions.append(f"{fb.TENANTS[t]['name']} is down for the change: written notice to the tenant before the window")
        else:
            conditions.append(f"{fb.TENANTS[t]['name']} {what}: watch uplink utilisation and stop if it passes 90%")
    if ch["kind"] == "add_leaf":
        need = len(ch["targets"])
        for sp in fb.SPINES:
            free = fb.spine_ports_free(sp)
            evidence.append(f"ports:{sp}")
            if free < need:
                reasons.append(f"{sp} has {free} free port(s) and the change needs {need}")
                window_only = False
            elif free == need:
                conditions.append(f"{sp} has no free port left afterwards: order spine expansion before the next scale-out")
    verdict = REJECT if reasons else CONDITIONAL if conditions else APPROVE
    out = {"change": ch, "verdict": verdict, "reasons": reasons, "conditions": conditions, "lost_links": lost_links(ch),
           "start": ch["start"], "end": fb.fmt(end), "minutes": dur, "tenants": state["tenants"],
           "leaves": {k: {**v, "util": None if v["util"] is None else round(v["util"], 3)} for k, v in state["leaves"].items()},
           "evidence": list(dict.fromkeys(evidence)), "suggested_window": None, "alternative": None}
    if verdict == REJECT and window_only:
        out["suggested_window"] = _next_window(state, dur)
    if verdict == REJECT and allow_alternative and len(ch["targets"]) > 1 and ch["kind"] in ("upgrade_nos", "replace_hardware"):
        out["alternative"] = _rolling(ch)
    return out


def _next_window(state: dict, dur: int) -> dict | None:
    hit = [fb.TENANTS[t]["quiet"] for t, ti in state["tenants"].items() if ti["impact"] in ("tight", "down")]
    lo, hi = max(fb.hm(a) for a, _ in hit), min(fb.hm(b) for _, b in hit)
    if hi - lo < dur:
        return None
    return {"start": fb.fmt(lo), "end": fb.fmt(lo + dur)}


def _rolling(ch: dict) -> dict:
    steps, t = [], fb.hm(ch["start"])
    for target in ch["targets"]:
        one = assess({**ch, "targets": [target], "start": fb.fmt(t)}, allow_alternative=False)
        steps.append({"target": target, "start": one["start"], "end": one["end"], "verdict": one["verdict"],
                      "reasons": one["reasons"], "conditions": one["conditions"]})
        t += one["minutes"]
    ok = all(s["verdict"] != REJECT for s in steps)
    return {"steps": steps, "ok": ok, "total_minutes": t - fb.hm(ch["start"]),
            "verdict": CONDITIONAL if ok else REJECT}


def facts(a: dict) -> str:
    tn = [fb.TENANTS[t]["name"] for t, ti in a["tenants"].items() if ti["impact"] != "none"]
    worst = max((v["util"] or 0 for v in a["leaves"].values()), default=0)
    return (f"{a['change']['title']}; {len(a['lost_links'])} link(s) out of service; busiest leaf at {round(worst * 100)}% of uplink; "
            f"tenants impacted: {', '.join(tn) or 'none'}; verdict {a['verdict']}")


def template(a: dict) -> str:
    tn = [fb.TENANTS[t]["name"] for t, ti in a["tenants"].items() if ti["impact"] != "none"]
    worst = max((v["util"] or 0 for v in a["leaves"].values()), default=0)
    who = ", ".join(tn) if tn else "no tenant"
    return (f"{len(a['lost_links'])} link(s) leave service and the busiest leaf runs at {round(worst * 100)}% of its uplink. "
            f"Tenants impacted: {who}. Verdict: {a['verdict']}.")
