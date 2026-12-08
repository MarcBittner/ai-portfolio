"""Investigation agent: read-only tools, hypotheses with pass/fail criteria, cited conclusion."""
from __future__ import annotations

import re

from . import detect, slo
from .generate import SERVICES, hhmm
from .runbooks import BY_ID, search

LABELS = {
    "bad_deploy": "Bad release (new model-server image exhausts GPU memory)",
    "gpu_saturation": "GPU pool saturated by a traffic surge",
    "dependency_failure": "External chain RPC provider degraded",
    "noisy_alert": "Noisy alert: short spike, no sustained burn",
    "config_drift": "Autoscaler limit changed outside GitOps",
    "false_alarm": "False alarm: approved maintenance window",
    "inconclusive": "No hypothesis fits the evidence",
}
PRIORITY = ["false_alarm", "noisy_alert", "dependency_failure", "bad_deploy", "config_drift", "gpu_saturation"]
RUNBOOK_FOR = {"bad_deploy": "RB-DEPLOY/1", "gpu_saturation": "RB-CAP/1", "dependency_failure": "RB-DEP/1",
               "noisy_alert": "RB-ALERT/1", "config_drift": "RB-DRIFT/1", "false_alarm": "RB-MAINT/1"}
QUERIES = {
    "bad_deploy": "errors step up after ArgoCD sync GPU memory pod restarts roll back revision",
    "gpu_saturation": "GPU utilisation above 95 percent pending pods autoscaler maximum add capacity",
    "dependency_failure": "RPC provider degraded block lag peers failover secondary",
    "noisy_alert": "single 5-minute window spike cleared multi-window burn noisy page",
    "config_drift": "manual change outside GitOps OutOfSync autoscaler limit re-sync from Git",
    "false_alarm": "node NotReady inside approved change window planned maintenance",
}


def ts_id(tag: str, a: int, b: int) -> str:
    return f"ts:{tag}:{max(0, a)}-{b}"


class Ctx:
    def __init__(self, inc: dict):
        self.inc = inc
        self.tags = inc["tags"]
        self.alarm = inc["alarm"]
        self.f = {t: detect.analyze(s["series"], s["sd"]) for t, s in self.tags.items()}
        self.af = self.f[self.alarm["tag"]]
        self.onset = self.af["onset"] if self.af["onset"] is not None else self.alarm["t"]
        self.now = inc["now"]

    def sus(self, tag: str) -> bool:
        return detect.sustained(self.f[tag])

    def moved(self, tag: str, direction: str | None = None) -> bool:
        f = self.f[tag]
        return self.sus(tag) and (direction is None or f["direction"] == direction)

    def events(self, kind=None, svcs=None, lo=None, hi=None):
        return [e for e in self.inc["events"] if (kind is None or e["kind"] == kind)
                and (svcs is None or e["svc"] in svcs) and (lo is None or e["t"] >= lo) and (hi is None or e["t"] <= hi)]

    def chain(self, svc: str) -> set[str]:
        out, todo = set(), [svc]
        while todo:
            s = todo.pop()
            if s not in out:
                out.add(s)
                todo += SERVICES.get(s, {}).get("deps", [])
        return out

    def impacted(self) -> list[str]:
        return [t for t, s in self.tags.items() if s["kind"] == "error" and self.sus(t)]

    def culprit_deploys(self):
        errs = self.impacted()
        scope = set().union(*(self.chain(self.tags[t]["svc"]) for t in errs)) if errs else set()
        return self.events("deploy", scope, self.onset - 8, self.onset + 1)

    def series_ev(self, tags, a=None, b=None):
        a = self.onset - 10 if a is None else a
        b = self.onset + 12 if b is None else b
        return [ts_id(t, a, b) for t in tags]


def _c(text, ok, required=True, ev=()):
    return {"text": text, "ok": bool(ok), "required": required, "evidence": list(ev)}


def h_bad_deploy(c: Ctx):
    errs = c.impacted()
    dep = c.culprit_deploys()
    res = [t for t in ("gpu-pool-a.mem_pct", "k8s.pod_restarts", "gpu-pool-a.xid_count") if c.moved(t, "up")]
    return [
        _c("an error-rate series stepped up abruptly", any(c.f[t]["shape"] == "step" for t in errs), ev=c.series_ev(errs)),
        _c("a deploy to the failing service or one of its dependencies landed within 8 minutes before onset", dep,
           ev=[f"ev:{e['n']}" for e in dep]),
        _c("GPU memory, restarts or XID errors changed at the same moment (correlated resource anomaly)", res,
           False, c.series_ev(res)),
        _c("traffic is normal", not c.moved("inference-gw.rps"), ev=c.series_ev(["inference-gw.rps"])),
    ]


def h_saturation(c: Ctx):
    o = c.onset
    stale = c.events("deploy", {"inference-gw"}, o - 30, o + 1)
    return [
        _c("GPU utilisation is sustained above 95 percent", c.moved("gpu-pool-a.util", "up")
           and sum(c.tags["gpu-pool-a.util"]["series"][-5:]) / 5 > 95, ev=c.series_ev(["gpu-pool-a.util"], 0, c.now)),
        _c("request rate climbed at least 30 percent", c.moved("inference-gw.rps", "up")
           and c.tags["inference-gw.rps"]["series"][-1] > 1.3 * c.f["inference-gw.rps"]["baseline"],
           ev=c.series_ev(["inference-gw.rps"], 0, c.now)),
        _c("pods are pending for lack of capacity", c.moved("k8s.pending_pods", "up"),
           ev=c.series_ev(["k8s.pending_pods"], 0, c.now)),
        _c("no deploy to the inference gateway in the 30 minutes before onset", not stale, ev=[f"ev:{e['n']}" for e in stale]),
        _c("GPU nodes report no XID errors", not c.moved("gpu-pool-a.xid_count"), False),
    ]


def h_dependency(c: Ctx):
    o = c.onset
    prov = c.events("provider_status", None, o - 10, o + 5)
    own = ["gpu-pool-a.util", "gpu-pool-a.mem_pct", "k8s.pod_restarts", "k8s.pending_pods", "inference-gw.error_rate",
           "deploy-api.error_rate"]
    return [
        _c("RPC node lag or peer count moved sharply", c.moved("rpc-eth.block_lag", "up") or c.moved("rpc-eth.peers", "down"),
           ev=c.series_ev(["rpc-eth.block_lag", "rpc-eth.peers"])),
        _c("the provider's status page reported an incident at the time", prov, ev=[f"ev:{e['n']}" for e in prov]),
        _c("our own compute, pods and other services are normal", not any(c.moved(t) for t in own), ev=c.series_ev(own[:3])),
        _c("the RPC proxy error rate rose", c.moved("rpc-proxy.error_rate", "up"), False, c.series_ev(["rpc-proxy.error_rate"])),
    ]


def h_noisy(c: Ctx):
    tag = c.alarm["tag"]
    s = c.tags[tag]
    bc = slo.burn_check(s["series"], slo.TIERS[SERVICES[s["svc"]]["tier"]]["slo"])
    return [
        _c(f"the alarm series is a spike of at most 3 samples that has already cleared (shape: {c.af['shape']})",
           c.af["shape"] == "spike", ev=[ts_id(tag, c.onset - 8, c.onset + 12)]),
        _c(f"the 30-minute window never reached {slo.SLOW_BURN}x burn (peak {bc['peak_long_burn']}x)",
           bc["peak_long_burn"] < slo.SLOW_BURN, ev=[ts_id(tag, 0, c.now)]),
        _c("no other series moved", not any(c.sus(t) for t in c.tags if t != tag),
           ev=c.series_ev(["inference-gw.p99_ms", "gpu-pool-a.util"])),
        _c("no deploy or manual change near onset", not c.events("deploy", None, c.onset - 15, c.onset + 1)
           and not c.events("manual_change", None, c.onset - 15, c.onset + 1), False),
    ]


def h_drift(c: Ctx):
    o = c.onset
    man = c.events("manual_change", None, o - 6, o + 2)
    dd = c.events("drift_detected", None, o - 2, o + 15)
    return [
        _c("a manual change was made outside GitOps just before onset", man, ev=[f"ev:{e['n']}" for e in man]),
        _c("ArgoCD reported the application OutOfSync", dd, ev=[f"ev:{e['n']}" for e in dd]),
        _c("replica count stepped down", c.moved("inference-gw.replicas", "down"),
           ev=c.series_ev(["inference-gw.replicas"], 0, c.now)),
        _c("request rate did not rise", not c.moved("inference-gw.rps", "up"), ev=c.series_ev(["inference-gw.rps"], 0, c.now)),
        _c("no deploy in the hour before onset", not c.events("deploy", {"inference-gw"}, o - 60, o + 1), False),
    ]


def h_false_alarm(c: Ctx):
    t = c.alarm["t"]
    win = [e for e in c.events("maintenance") if e["window"][0] <= t <= e["window"][1]]
    errs = [x for x, s in c.tags.items() if s["kind"] == "error"]
    node = c.tags["gpu-pool-a.nodes_ready"]["series"]
    return [
        _c(f"the alert ({hhmm(t)}) falls inside an approved maintenance window", win, ev=[f"ev:{e['n']}" for e in win]),
        _c("no error-rate series moved: users saw no impact", not any(c.sus(x) for x in errs), ev=c.series_ev(errs, 0, c.now)),
        _c("the node count recovers by the end of the window", win and node[min(win[0]["window"][1] + 2, c.now)] == node[0],
           False, [ts_id("gpu-pool-a.nodes_ready", 0, c.now)]),
    ]


HYPOTHESES = {
    "bad_deploy": ("Bad release", h_bad_deploy),
    "gpu_saturation": ("GPU saturation from traffic", h_saturation),
    "dependency_failure": ("External dependency failure", h_dependency),
    "noisy_alert": ("Noisy alert", h_noisy),
    "config_drift": ("Configuration drift", h_drift),
    "false_alarm": ("False alarm (planned maintenance)", h_false_alarm),
}


def investigate(inc: dict) -> dict:
    c = Ctx(inc)
    steps: list[dict] = []

    def step(tool, args, summary, ev=()):
        steps.append({"n": len(steps) + 1, "tool": tool, "args": args, "summary": summary, "evidence": list(ev)})

    al, atag = inc["alarm"], c.tags[inc["alarm"]["tag"]]
    step("get_alert", {}, f"{al['text']} at {al['time']} (value {al['value']} {atag['unit']}). Data ends {inc['now_time']}.",
         [ts_id(al["tag"], al["t"] - 15, inc["now"])])
    moved = [(t, c.f[t]) for t in c.tags if c.f[t]["shape"] != "normal"]
    step("scan_metrics", {"series": len(c.tags)},
         f"{len(c.tags)} series scanned, {len(moved)} moved: "
         + ("; ".join(f"{t} {f['shape']} {f['direction']} from {hhmm(f['onset'])}" for t, f in moved) or "none"),
         [ts_id(t, f["onset"] - 10, inc["now"]) for t, f in moved])
    af = c.af
    step("change_point", {"series": al["tag"]},
         f"{al['tag']} is a {af['shape']} {af.get('direction', '')}: baseline {af['baseline']} {atag['unit']}, onset {hhmm(c.onset)}"
         + (f", settles near {af['level']}" if "level" in af else f", peak {af.get('peak')}") + ".",
         [ts_id(al["tag"], c.onset - 10, c.onset + 12)])
    near = [e for e in inc["events"] if c.onset - 60 <= e["t"] <= c.onset + 15]
    step("list_events", {"from": hhmm(c.onset - 60), "to": hhmm(c.onset + 15)},
         f"{len(near)} events: " + ("; ".join(f"{e['time']} {e['svc']} {e['kind']}: {e['text']}" for e in near) or "none"),
         [f"ev:{e['n']}" for e in near])
    svc = atag["svc"]
    bc = slo.burn_check(atag["series"], slo.TIERS[SERVICES[svc]["tier"]]["slo"]) if atag["kind"] == "error" else None
    if bc is None:
        errs = c.impacted()
        bc = slo.burn_check(c.tags[errs[0]]["series"], slo.TIERS[SERVICES[c.tags[errs[0]]["svc"]]["tier"]]["slo"]) if errs else None
    step("burn_rate", {"windows": f"{slo.SHORT_W}m/{slo.LONG_W}m"},
         ("no error series is burning budget" if bc is None or bc["peak_short_burn"] < 1 else
          f"peak {bc['peak_short_burn']}x over 5m, {bc['peak_long_burn']}x over 30m; single-window rule pages at "
          f"{hhmm(bc['single_window_page_at']) if bc['single_window_page_at'] is not None else 'never'}, multi-window rule at "
          f"{hhmm(bc['multi_window_page_at']) if bc['multi_window_page_at'] is not None else 'never'}"),
         [ts_id(t, 0, inc["now"]) for t in c.impacted()[:1]])

    hyps = []
    for hid, (name, fn) in HYPOTHESES.items():
        crit = fn(c)
        supported = all(x["ok"] for x in crit if x["required"])
        hyps.append({"id": hid, "name": name, "supported": supported, "score": round(sum(x["ok"] for x in crit) / len(crit), 2),
                     "criteria": crit})
    step("test_hypotheses", {"n": len(hyps)},
         "; ".join(f"{h['name']}: {'SUPPORTED' if h['supported'] else 'rejected'} "
                   f"({sum(x['ok'] for x in h['criteria'])}/{len(h['criteria'])})" for h in hyps),
         [e for h in hyps if h["supported"] for x in h["criteria"] for e in x["evidence"]])
    sup = sorted((h for h in hyps if h["supported"]), key=lambda h: (-h["score"], PRIORITY.index(h["id"])))
    win = sup[0] if sup else None
    q = QUERIES[win["id"]] if win else al["text"]
    hits = search(q, 1)
    if win and hits:
        step("search_runbooks", {"query": q}, f"top section {hits[0]['id']}: {hits[0]['title']}", [f"rb:{hits[0]['id']}"])
    else:
        step("search_runbooks", {"query": q}, "no hypothesis supported; nothing to retrieve", [])
    return _conclude(c, steps, hyps, win, sup, hits[0]["id"] if hits else None)


def _conclude(c: Ctx, steps, hyps, win, sup, section) -> dict:
    inc = c.inc
    base = {"incident": inc["id"], "seed": inc["seed"], "alarm": inc["alarm"], "steps": steps, "hypotheses": hyps}
    if not win:
        return {**base, "conclusion": {"cause": "inconclusive", "label": LABELS["inconclusive"], "confidence": "none",
                                       "text": "No hypothesis fits the evidence. Escalate to the on-call engineer; no action is proposed.",
                                       "entities": [c.alarm["tag"]], "evidence": [ts_id(c.alarm["tag"], 0, inc["now"])]},
                "recommendation": {"section": None, "no_action": True, "actions": [], "text": "Escalate to on-call."}}
    sec = BY_ID[section]
    ev: list[str] = []
    for x in win["criteria"]:
        ev += [e for e in x["evidence"] if e not in ev]
    ev.append(f"rb:{sec['id']}")
    acts = [{"id": f"{inc['id']}:{a['kind']}", **a} for a in sec["actions"]]
    mutating = [a for a in acts if a["mutating"]]
    text = _explain(c, win["id"])
    rec = {"section": sec["id"], "no_action": not mutating, "actions": acts,
           "text": (f"Per {sec['id']} ({sec['title']}): " + "; ".join(a["title"] for a in acts)) if mutating
           else f"No action. Per {sec['id']} ({sec['title']}) nothing needs changing in production."}
    return {**base, "conclusion": {"cause": win["id"], "label": LABELS[win["id"]],
                                   "confidence": "high" if len(sup) == 1 else "medium", "text": text,
                                   "entities": [c.tags[c.alarm["tag"]]["svc"], c.alarm["tag"]], "evidence": ev,
                                   "also_supported": [h["id"] for h in sup[1:]]},
            "recommendation": rec}


def _explain(c: Ctx, cause: str) -> str:
    a, f, al, o = c.tags[c.alarm["tag"]], c.af, c.alarm, c.onset
    u = a["unit"]
    base = f"{al['tag']} left its baseline of {f['baseline']} {u} at {hhmm(o)}"
    if cause == "bad_deploy":
        e = c.culprit_deploys()[0]
        mem = c.f["gpu-pool-a.mem_pct"]
        gpu = f" GPU memory rose from {mem['baseline']} to {mem['level']} percent at the same time." if c.moved("gpu-pool-a.mem_pct", "up") else ""
        return f"{base} one minute after: {e['text']}.{gpu}"
    if cause == "gpu_saturation":
        rps = c.f["inference-gw.rps"]
        return (f"Request rate rose from {rps['baseline']} to {rps['level']} req/s; GPU utilisation is at "
                f"{c.tags['gpu-pool-a.util']['series'][-1]} percent and pods are pending. No release shipped.")
    if cause == "dependency_failure":
        e = c.events("provider_status", None, o - 10, o + 5)[0]
        return f"{e['svc']} reported an incident at {e['time']}; RPC block lag and peers moved while our own compute is normal."
    if cause == "noisy_alert":
        return (f"{al['tag']} spiked to {f['peak']} {u} for {f['end'] - f['onset'] + 1} sample(s) and cleared. "
                f"The 5-minute rule paged but the 30-minute window never reached {slo.SLOW_BURN}x.")
    if cause == "config_drift":
        e = c.events("manual_change", None, o - 6, o + 2)[0]
        return f"{e['time']}: {e['text']}. Replicas fell and p99 climbed; ArgoCD flagged the drift. Traffic is normal."
    e = c.events("maintenance")[0]
    return f"{e['text']}. No error series moved; the node returns when the window ends."


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+(?:\.\d+)?", text))
