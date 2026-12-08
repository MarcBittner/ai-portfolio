"""Investigation agent: read-only tools, explicit hypotheses with pass/fail criteria, cited conclusion."""
from __future__ import annotations

import re

from . import detect, fabric, impact, topology
from .generate import CHANGE_KINDS, hhmm
from .retrieve import search
from .runbook import BY_ID

LABELS = {
    "optic_degradation": "Degrading optic or dirty connector",
    "link_flap": "Recurring carrier flaps on a node link (cable, seat or NIC)",
    "ecmp_imbalance": "Unbalanced ECMP spread (hash polarisation)",
    "firmware_regression": "Firmware regression after a rollout wave",
    "topology_drift": "Cable is not where NetBox says it is",
    "planned_maintenance": "Expected alarm inside an approved maintenance window",
    "inconclusive": "No hypothesis fits the evidence",
}
PRIORITY = ["planned_maintenance", "firmware_regression", "topology_drift", "link_flap", "optic_degradation",
            "ecmp_imbalance"]
MAINT_LOSS_MAX = 0.1


def ts_id(tag: str, a: int, b: int) -> str:
    return f"ts:{tag}:{max(0, a)}-{b}"


class Ctx:
    def __init__(self, inc: dict):
        self.inc = inc
        self.tags = inc["tags"]
        self.alarm = inc["alarm"]
        self.atag = self.tags[self.alarm["tag"]]
        self.link = self.atag["link"]
        self.metric = self.atag["metric"]
        self.leaf = fabric.leaf_of(self.link)
        self.devs = fabric.link_devices(self.link)
        self.f = {t: detect.analyze(s["series"], s["kind"]) for t, s in self.tags.items()}
        self.af = self.f[self.alarm["tag"]]
        self.onset = self.af["onset"] if self.af["onset"] is not None else self.alarm["t"]
        self.diff = inc["topology"]["diff"]
        self.impact = impact.estimate(self.tags, inc["job"], inc["n"])

    def tag(self, link: str | None, metric: str) -> str | None:
        t = f"{link}.{metric}"
        return t if link and t in self.tags else None

    def fl(self, link: str | None, metric: str) -> dict | None:
        t = self.tag(link, metric)
        return self.f[t] if t else None

    def anomalous(self, tag: str) -> bool:
        return self.f[tag]["shape"] != "normal"

    def moved(self, f: dict | None, direction: str, kinds=("step", "drift")) -> bool:
        return bool(f and f["shape"] in kinds and f["direction"] == direction)

    def events(self, eq=None, kind=None, lo=None, hi=None):
        eqs = None if eq is None else (eq if isinstance(eq, list) else [eq])
        kinds = None if kind is None else (kind if isinstance(kind, (list, tuple)) else [kind])
        return [e for e in self.inc["events"]
                if (eqs is None or e["eq"] in eqs) and (kinds is None or e["kind"] in kinds)
                and (lo is None or e["t"] >= lo) and (hi is None or e["t"] <= hi)]

    def ts(self, link, metric, a=0, b=None):
        t = self.tag(link, metric)
        return [ts_id(t, a, self.inc["now"] if b is None else b)] if t else []


def _c(text, ok, required=True, ev=()):
    return {"text": text, "ok": bool(ok), "required": required, "evidence": list(ev)}


def _changes(c: Ctx, devs, lo, hi):
    return c.events(devs, CHANGE_KINDS, lo, hi)


def h_optic(c: Ctx):
    L, o = c.link, c.onset
    crc, rx, ut = c.fl(L, "crc_ppm"), c.fl(L, "rx_dbm"), c.fl(L, "util_pct")
    sib = fabric.sibling(L)
    ch = _changes(c, c.devs, o - 60, o + 1)
    sib_bad = [t for m in ("rx_dbm", "crc_ppm") if (t := c.tag(sib, m)) and c.anomalous(t)]
    return [
        _c(f"frame errors on {L} drift up steadily", crc and crc["shape"] == "drift" and crc["direction"] == "up",
           ev=c.ts(L, "crc_ppm")),
        _c("receive power on the same link drifts down, starting within 20 min of the errors",
           rx and rx["shape"] == "drift" and rx["direction"] == "down" and crc and abs(rx["onset"] - crc["onset"]) <= 20,
           ev=c.ts(L, "rx_dbm")),
        _c("link utilisation did not change (traffic is not the driver)", ut and ut["shape"] == "normal",
           ev=c.ts(L, "util_pct")),
        _c("no firmware, configuration or cabling change on the link's devices in the hour before onset", not ch),
        _c("the sibling uplink on the same leaf is healthy", c.tag(sib, "rx_dbm") and not sib_bad,
           False, c.ts(sib, "rx_dbm") + c.ts(sib, "crc_ppm")),
    ]


def h_flap(c: Ctx):
    L, o = c.link, c.onset
    fl = c.fl(L, "flaps")
    ct = c.tag(L, "crc_ppm")
    ft = c.tag(L, "flaps")
    fm = {i for i, v in enumerate(c.tags[ft]["series"]) if v > 0} if ft else set()
    near = {m + d for m in fm for d in (-1, 0, 1, 2)}
    errs = set(detect.exceed(c.tags[ct]["series"])) if ct else None
    ch = _changes(c, c.devs, o - 60, o + 1)
    peer = [t for t, s in c.tags.items() if s["metric"] == "flaps" and s["link"] != L and c.anomalous(t)]
    rx = c.fl(L, "rx_dbm")
    return [
        _c(f"{L} flapped in {fl['minutes'] if fl and fl['shape'] == 'flapping' else 0} separate minutes (recurring)",
           fl and fl["shape"] == "flapping", ev=c.ts(L, "flaps")),
        _c("frame errors occur only around the flap minutes", errs is not None and errs <= near, ev=c.ts(L, "crc_ppm")),
        _c("no firmware, configuration or cabling change on the link's devices in the hour before onset", not ch),
        _c("optics are not drifting", not (rx and rx["shape"] == "drift"), False, c.ts(L, "rx_dbm")),
        _c("other links on the same leaf do not flap", not peer, False),
    ]


def h_ecmp(c: Ctx):
    L = c.link
    ut, sib = c.fl(L, "util_pct"), fabric.sibling(L)
    su, crc, pfc = c.fl(sib, "util_pct"), c.fl(L, "crc_ppm"), c.fl(L, "pfc_pps")
    start = c.events(c.leaf, "job_start", c.onset - 10, c.onset + 2)
    return [
        _c(f"utilisation on {L} rose past its limit", c.metric == "util_pct" and c.moved(ut, "up"),
           ev=c.ts(L, "util_pct")),
        _c("the sibling uplink fell by 15 points or more", c.moved(su, "down") and su["shift"] <= -15,
           ev=c.ts(sib, "util_pct")),
        _c("no frame errors on the busy link", crc and crc["shape"] == "normal", ev=c.ts(L, "crc_ppm")),
        _c("no firmware, configuration or cabling change on the leaf in the hour before onset",
           not _changes(c, [c.leaf, *c.devs], c.onset - 60, c.onset + 1)),
        _c("PFC pauses rose on the busy link", c.moved(pfc, "up"), False, c.ts(L, "pfc_pps")),
        _c("a new job started just before onset", start, False, [f"ev:{e['n']}" for e in start]),
    ]


def h_fw(c: Ctx):
    o, leaf = c.onset, c.leaf
    push = c.events(leaf, "firmware_push", o - 5, o + 1)
    leaf_crc = [t for t, s in c.tags.items() if s["metric"] == "crc_ppm" and leaf in fabric.link_devices(s["link"])]
    stepped = [t for t in leaf_crc if t != c.alarm["tag"] and c.f[t]["shape"] == "step" and c.f[t]["direction"] == "up"]
    other_crc = [t for t, s in c.tags.items() if s["metric"] == "crc_ppm" and t not in leaf_crc and c.anomalous(t)]
    leaf_rx = [t for t, s in c.tags.items() if s["metric"] == "rx_dbm" and leaf in fabric.link_devices(s["link"])
               and c.anomalous(t)]
    drift = [d for d in c.diff if d["type"] == "firmware_drift" and d["key"] == leaf]
    return [
        _c(f"frame errors on {c.link} stepped up", c.metric == "crc_ppm" and c.af["shape"] == "step"
           and c.af["direction"] == "up", ev=c.ts(c.link, "crc_ppm", o - 10, o + 10)),
        _c(f"at least two other ports on {leaf} stepped up at the same moment", len(stepped) >= 2,
           ev=[ts_id(t, o - 10, o + 10) for t in stepped]),
        _c(f"a firmware push on {leaf} was logged within 5 min before onset ({hhmm(o)})", push,
           ev=[f"ev:{e['n']}" for e in push]),
        _c("links on other switches show no new errors", not other_crc, False),
        _c("optics on the leaf are normal", not leaf_rx, False),
        _c("NetBox reconciliation shows the leaf running a version other than its target", drift, False,
           [d["id"] for d in drift]),
    ]


def h_topology(c: Ctx):
    o, L = c.onset, c.link
    moved = [d for d in topology.drift(c.diff) if d["type"] in ("moved", "unexpected", "missing")]
    devs = {x for d in moved for x in d["devices"]}
    wo = c.events(sorted(devs), "rack_workorder", o - 90, o + 1)
    sib = fabric.sibling(L)
    up, sup = c.fl(L, "util_pct"), c.fl(sib, "util_pct")
    crc = c.fl(L, "crc_ppm")
    return [
        _c("NetBox reconciliation found a cable that is not where it is declared", moved, ev=[d["id"] for d in moved]),
        _c("a cabling work order closed on those devices in the 90 min before onset", wo,
           ev=[f"ev:{e['n']}" for e in wo]),
        _c("both uplinks of the leaf rose together (traffic now crosses the spine)",
           c.moved(up, "up") and c.moved(sup, "up"), ev=c.ts(L, "util_pct") + c.ts(sib, "util_pct")),
        _c("no frame errors on the alarm link", crc and crc["shape"] == "normal", False, c.ts(L, "crc_ppm")),
    ]


def h_maint(c: Ctx):
    t, L = c.alarm["t"], c.link
    win = [e for e in c.events(L, "maintenance_window") if e["window"][0] <= t <= e["window"][1]]
    exp = [d for d in c.diff if d["expected"] and d["key"] == L]
    errs = [x for x, s in c.tags.items() if s["metric"] in ("crc_ppm", "flaps") and c.anomalous(x)]
    return [
        _c(f"the alarm ({hhmm(t)}) falls inside an approved maintenance window on {L}", win,
           ev=[f"ev:{e['n']}" for e in win]),
        _c("NetBox marks the same cable as under maintenance for that window", exp, ev=[d["id"] for d in exp]),
        _c("no frame errors or flaps anywhere in the telemetry", not errs),
        _c(f"the job lost less than {MAINT_LOSS_MAX} GPU-hours", c.impact["lost_gpu_hours"] < MAINT_LOSS_MAX, False,
           ["imp:job"]),
    ]


HYPOTHESES = {
    "optic_degradation": ("Degrading optic", h_optic, "receive power falling with rising frame errors optic"),
    "link_flap": ("Recurring flaps", h_flap, "recurring flaps on a node link carrier"),
    "ecmp_imbalance": ("Unbalanced ECMP spread", h_ecmp, "one uplink saturated while the sibling uplink is idle"),
    "firmware_regression": ("Firmware regression", h_fw, "errors on every port of one switch after a firmware push"),
    "topology_drift": ("Cable moved from its declared port", h_topology,
                       "node found at a different port than NetBox cable"),
    "planned_maintenance": ("Planned maintenance", h_maint, "alarms inside an approved maintenance window"),
}


def investigate(inc: dict) -> dict:
    c = Ctx(inc)
    steps: list[dict] = []

    def step(tool, args, summary, ev=()):
        steps.append({"n": len(steps) + 1, "tool": tool, "args": args, "summary": summary, "evidence": list(ev)})

    al, af = inc["alarm"], c.af
    step("get_alarm", {}, f"{al['text']}. Series window ends {inc['now_time']}.", [ts_id(al["tag"], al["t"] - 15, inc["now"])])
    anomalous = [(t, c.f[t]) for t in c.tags if c.anomalous(t)]
    parts = [f"{t}: {f['shape']} {f.get('direction', '')} from {hhmm(f['onset'])}" for t, f in anomalous]
    step("scan_links", {"links": len({s["link"] for s in c.tags.values()})},
         f"{len(c.tags)} link metrics scanned; {len(anomalous)} anomalous: " + ("; ".join(parts) or "none")
         + f"; {len(c.tags) - len(anomalous)} normal.", [ts_id(t, f["onset"] - 10, inc["now"]) for t, f in anomalous])
    if af["shape"] in ("flapping", "burst"):
        what = f"{al['tag']} flapped in {af['minutes']} minutes, {af['total']} flaps in all, first at {hhmm(af['onset'])}"
    elif af["shape"] in ("step", "drift"):
        what = (f"{al['tag']} is a {af['shape']} {af['direction']}: baseline {af['baseline']} {c.atag['unit']}, onset "
                f"{hhmm(c.onset)}, settles at {af['level']}")
    else:
        what = f"{al['tag']} shows a {af['shape']} at {hhmm(c.onset)}"
    step("change_point", {"tag": al["tag"]}, what + ".", [ts_id(al["tag"], c.onset - 10, c.onset + 12)])
    near = [e for e in inc["events"] if c.onset - 60 <= e["t"] <= c.onset + 5 or e["kind"] == "maintenance_window"]
    step("events_near", {"from": hhmm(c.onset - 60), "to": hhmm(c.onset + 5)},
         f"{len(near)} events: " + ("; ".join(f"{e['time']} {e['eq']} {e['kind']}: {e['text']}" for e in near) or "none"),
         [f"ev:{e['n']}" for e in near])
    dr = topology.drift(c.diff)
    ex = [d for d in c.diff if d["expected"]]
    step("reconcile_netbox", {"cables": len(inc["topology"]["declared"]["cables"])},
         f"{len(dr)} discrepancies, {len(ex)} expected (covered by a maintenance window): "
         + ("; ".join(d["text"] for d in c.diff) or "declared and observed state agree"), [d["id"] for d in c.diff])
    ver = _verify_changes(c)
    step("verify_changes", {"events": len(ver)},
         "; ".join(f"{v['text']}: {v['verdict']}" for v in ver) or "no change events in the window",
         [f"ev:{v['n']}" for v in ver] + [e for v in ver for e in v["evidence"]])
    im = c.impact
    step("estimate_impact", {"job": inc["job"]["id"], "gpus": inc["job"]["gpus"]},
         f"{im['lost_gpu_hours']} GPU-hours lost so far ({im['degraded_min']} degraded minutes, peak slowdown "
         f"{round(im['peak_slowdown'] * 100)} %); job goodput {round(im['goodput_sli'] * 100, 2)} % against the "
         f"{round(im['slo'] * 100, 1)} % SLO; {im['budget_burn_pct']} % of the 30-day fleet error budget "
         f"({im['budget_30d_gpu_hours']} GPU-hours); "
         f"{im['gpu_hours_per_day_if_unfixed']} GPU-hours per day if left as is.", ["imp:job"])

    hyps = []
    for hid, (name, fn, q) in HYPOTHESES.items():
        crit = fn(c)
        supported = all(x["ok"] for x in crit if x["required"])
        hit = search(q, 1)
        hyps.append({"id": hid, "name": name, "supported": supported,
                     "score": round(sum(x["ok"] for x in crit) / len(crit), 2), "criteria": crit,
                     "runbook": hit[0]["id"] if hit else None})
    step("test_hypotheses", {"n": len(hyps)},
         "; ".join(f"{h['name']}: {'SUPPORTED' if h['supported'] else 'rejected'} "
                   f"({sum(x['ok'] for x in h['criteria'])}/{len(h['criteria'])})" for h in hyps),
         [e for h in hyps if h["supported"] for x in h["criteria"] for e in x["evidence"]])
    sup = sorted((h for h in hyps if h["supported"]), key=lambda h: (-h["score"], PRIORITY.index(h["id"])))
    win = sup[0] if sup else None
    if win:
        q = HYPOTHESES[win["id"]][2]
        step("search_runbook", {"query": q}, f"top section {win['runbook']}: {BY_ID[win['runbook']]['title']}",
             [f"rb:{win['runbook']}"])
    else:
        step("search_runbook", {"query": al["text"]}, "no hypothesis supported; nothing to retrieve", [])
    return _conclude(c, steps, hyps, win, sup, ver)


def _verify_changes(c: Ctx) -> list[dict]:
    o, out = c.onset, []
    for e in c.events(None, CHANGE_KINDS, o - 60, o + 5):
        devs = [e["eq"]]
        pre_lo, post_hi = max(0, e["t"] - 20), min(c.inc["n"], e["t"] + 16)
        worse, ev = [], []
        for t, s in c.tags.items():
            if s["metric"] not in ("crc_ppm", "flaps") or not set(devs) & set(fabric.link_devices(s["link"])):
                continue
            pre = sorted(s["series"][pre_lo:e["t"]])[len(s["series"][pre_lo:e["t"]]) // 2]
            post_vals = sorted(s["series"][e["t"] + 1:post_hi])
            post = post_vals[len(post_vals) // 2]
            _, sd = detect.baseline(s["series"])
            if post - pre > detect.THRESH * sd:
                worse.append(t)
                ev.append(ts_id(t, e["t"] - 10, e["t"] + 15))
        verdict = (f"REGRESSED on {len(worse)} link metric(s): " + ", ".join(worse)) if worse else \
            "error counters held at baseline"
        out.append({"n": e["n"], "text": f"{e['time']} {e['kind']} on {e['eq']}", "verdict": verdict, "evidence": ev,
                    "regressed": bool(worse)})
    return out


def _params(c: Ctx, cause: str) -> dict:
    p = {"link": c.link, "leaf": c.leaf, "target": fabric.FIRMWARE_TARGET, "node": "", "declared": "", "observed": ""}
    mv = [d for d in c.diff if d["type"] == "moved" and not d["expected"]]
    if mv:
        p.update(node=mv[0]["key"].split("~")[0], declared=mv[0]["declared"].split(" <-> ")[0],
                 observed=mv[0]["observed"].split(" <-> ")[0])
    return p


class _Safe(dict):
    def __missing__(self, key):
        return ""


def _n(x: float) -> str:
    return str(round(x)) if abs(x) >= 100 else f"{x:.1f}"


def _tail(c: Ctx) -> str:
    im = c.impact
    s = f" So far {im['lost_gpu_hours']} GPU-hours lost ({im['budget_burn_pct']} % of the 30-day error budget)."
    if im["hours_to_exhaust_budget"] is not None:
        s += (f" Left as is: {im['gpu_hours_per_day_if_unfixed']} GPU-hours per day, "
              f"the budget is gone in {im['hours_to_exhaust_budget']} hours.")
    return s


def _conclude(c: Ctx, steps, hyps, win, sup, ver) -> dict:
    inc = c.inc
    base = {"incident": inc["id"], "seed": inc["seed"], "alarm": inc["alarm"], "steps": steps, "hypotheses": hyps,
            "impact": {k: v for k, v in c.impact.items() if k != "per_min"}, "changes": ver}
    if not win:
        return {**base, "conclusion": {"cause": "inconclusive", "label": LABELS["inconclusive"], "confidence": "none",
                                       "text": "No hypothesis fits the evidence. Escalate to the network on-call engineer; "
                                               "no automatic action is proposed." + _tail(c),
                                       "entities": [c.link], "evidence": [f"ts:{inc['alarm']['tag']}:0-{inc['now']}", "imp:job"]},
                "recommendation": {"section": None, "no_action": True, "actions": [], "text": "Escalate to on-call."}}
    sec = BY_ID[win["runbook"]]
    ev: list[str] = []
    for x in win["criteria"]:
        for e in x["evidence"]:
            if e not in ev:
                ev.append(e)
    for e in ("imp:job", f"rb:{sec['id']}"):
        if e not in ev:
            ev.append(e)
    params = _Safe(_params(c, win["id"]))
    acts = [{"id": f"{inc['id']}:{a['kind']}", **a, "title": a["title"].format_map(params)} for a in sec["actions"]]
    mutating = [a for a in acts if a["mutating"]]
    rec = {"section": sec["id"], "no_action": not mutating, "actions": acts,
           "text": f"Per {sec['id']} ({sec['title']}): " + "; ".join(a["title"] for a in acts) if mutating else
           f"No action. Per {sec['id']} ({sec['title']}) this is expected."}
    ent = sorted({c.link, *c.devs})
    return {**base, "conclusion": {"cause": win["id"], "label": LABELS[win["id"]],
                                   "confidence": "high" if len(sup) == 1 else "medium",
                                   "text": _explain(c, win["id"], ver) + _tail(c), "entities": ent, "evidence": ev,
                                   "also_supported": [h["id"] for h in sup[1:]]},
            "recommendation": rec}


def _explain(c: Ctx, cause: str, ver: list[dict]) -> str:
    af, o, L = c.af, c.onset, c.link
    if cause == "optic_degradation":
        rx = c.fl(L, "rx_dbm")
        return (f"{L}: receive power fell from {_n(rx['baseline'])} to {_n(rx['level'])} dBm while frame errors rose to "
                f"{_n(af['level'])} ppm, with traffic unchanged and no change event. Its sibling uplink is healthy.")
    if cause == "link_flap":
        return (f"{L} flapped {af['total']} times in {af['minutes']} separate minutes from {hhmm(af['onset'])}; "
                f"errors occur only at the flaps and optics are stable.")
    if cause == "ecmp_imbalance":
        sib = fabric.sibling(L)
        return (f"{L} went from {_n(af['baseline'])} to {_n(af['level'])} % utilisation at {hhmm(o)} while "
                f"{sib} fell to {_n(c.fl(sib, 'util_pct')['level'])} %; no errors, optics fine.")
    if cause == "firmware_regression":
        e = c.events(c.leaf, "firmware_push", o - 5, o + 1)[0]
        return (f"{c.leaf} took a firmware push at {e['time']} ({e['text']}) and every port on it "
                f"stepped up to {_n(af['level'])} ppm frame errors; its running version is not its NetBox target.")
    if cause == "topology_drift":
        d = next(x for x in topology.drift(c.diff) if x["type"] == "moved")
        return (f"{d['text']}. A work order closed on that rack just before {hhmm(o)} and both uplinks of {c.leaf} "
                f"rose together, so traffic that was local to the leaf now crosses the spine. No frame errors.")
    e = c.events(L, "maintenance_window")[0]
    return (f"{L} lost light at {c.alarm['time']} inside the approved window {hhmm(e['window'][0])}-"
            f"{hhmm(e['window'][1])} of {e['text'].split()[0]}; NetBox marks the cable as under maintenance and "
            f"no link shows errors or flaps.")


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))
