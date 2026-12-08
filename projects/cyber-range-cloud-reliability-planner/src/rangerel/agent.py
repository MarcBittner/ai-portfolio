"""The investigator. It forms six hypotheses, tests each with read-only tools, and concludes only
what the evidence confirms. Code decides; the model is used afterwards to phrase the summary."""

from __future__ import annotations

from typing import Any

from . import runbooks, slo
from .telemetry import ALERTS, REGIONS, SLO_SPINUP_MIN, Incident
from .tools import Tools

LABEL = {
    "bad_image": "bad image release", "quota_exhausted": "cloud quota exhausted",
    "provider_outage": "cloud provider zone failure", "noisy_alert": "noisy alert",
    "config_drift": "declared-versus-running drift", "false_alarm": "false alarm",
}
ORDER = ("bad_image", "config_drift", "quota_exhausted", "provider_outage", "noisy_alert", "false_alarm")
ASK = {
    "bad_image": "An image release caused it", "config_drift": "A hand-edited launch template caused it",
    "quota_exhausted": "Demand exceeded cloud quota", "provider_outage": "The cloud provider is failing",
    "noisy_alert": "The alert is real but harmless", "false_alarm": "The monitoring itself is wrong",
}
VERDICT = {"bad_image": "mitigate", "quota_exhausted": "mitigate", "provider_outage": "mitigate",
           "config_drift": "mitigate", "noisy_alert": "tune_alert", "false_alarm": "no_action"}


class Ctx:
    def __init__(self, inc: Incident):
        self.inc, self.tools = inc, Tools(inc)
        self.region = inc.alert["region"]
        self.other = next(r for r in REGIONS if r != self.region)
        self.fire = inc.alert["fired_at"]
        self.since = max(0, self.fire - 30)
        self._m: dict[tuple[str, str], dict[str, Any]] = {}

    def m(self, name: str, region: str | None = None) -> dict[str, Any]:
        k = (name, region or self.region)
        if k not in self._m:
            self._m[k] = self.tools.metric(name, k[1], self.since)
        return self._m[k]


def latest_change(c: Ctx) -> dict[str, Any]:
    """The change that most recently preceded the warm pool drop in the alerting cloud."""
    warm = c.m("warm_hit")
    ser = c.inc.series[("warm_hit", c.region)]
    onset = next((t for t in range(c.since, len(ser)) if ser[t] < warm["base"] - 10), c.fire)
    d = c.tools.deploys(c.since - 30, onset, c.region)
    cd = c.tools.config_diff(c.region)
    items = [(x["t"], "deploy", x, d["ev"]) for x in d["hits"]]
    items += [(x["t"], "config", x, cd["ev"]) for x in cd["events"]]
    best = max(items, key=lambda i: i[0]) if items else None
    return {"onset": onset, "best": best, "diff": cd["diff"], "dev": d["ev"], "cev": cd["ev"]}


def _chk(text: str, ok: bool, ev: str, required: bool = True) -> dict[str, Any]:
    return {"text": text, "ok": bool(ok), "ev": ev, "required": required}


def t_bad_image(c: Ctx) -> list[dict]:
    ch = latest_change(c)
    warm, bpm, zones = c.m("warm_hit"), c.m("builds_pm"), c.m("zones_up")
    best = ch["best"]
    ok = best is not None and best[1] == "deploy"
    txt = (f"the last change before the warm pool drop at {c.inc.clock(ch['onset'])} was an image release to {c.region} at "
           f"{c.inc.clock(best[0])} ({best[2]['from']} to {best[2]['to']})" if ok
           else f"the last change before the warm pool drop at {c.inc.clock(ch['onset'])} was not an image release")
    return [
        _chk(txt, ok, ch["dev"]),
        _chk(f"warm pool hit ratio fell from {warm['base']:.0f}% to {warm['low']:.0f}%",
             warm["base"] - warm["low"] >= 20, warm["ev"]),
        _chk(f"build demand is not up (peak {bpm['peak'] / bpm['base']:.1f}x baseline)", bpm["peak"] <= 1.3 * bpm["base"], bpm["ev"]),
        _chk(f"all placement zones up (lowest {zones['low']:.0f})", zones["low"] >= zones["base"] - 0.5, zones["ev"]),
    ]


def t_config_drift(c: Ctx) -> list[dict]:
    ch = latest_change(c)
    warm = c.m("warm_hit")
    spin_o = c.m("spinup_min", c.other)
    key = ch["diff"][0] if ch["diff"] else None
    best = ch["best"]
    ok = best is not None and best[1] == "config"
    return [
        _chk(f"running config differs from Terraform in {c.region}: {key['key']} declared {key['declared']}, live {key['live']}"
             if key else f"running config matches Terraform in {c.region}", key is not None, ch["cev"]),
        _chk(f"the last change before the warm pool drop at {c.inc.clock(ch['onset'])} was the console edit at {c.inc.clock(best[0])}"
             if ok else f"the last change before the warm pool drop at {c.inc.clock(ch['onset'])} was not a config edit", ok, ch["cev"]),
        _chk(f"warm pool hit ratio fell from {warm['base']:.0f}% to {warm['low']:.0f}%",
             warm["base"] - warm["low"] >= 20, warm["ev"]),
        _chk(f"{c.other} is healthy (spin-up p95 peak {spin_o['peak']:.1f} min)", spin_o["peak"] < SLO_SPINUP_MIN, spin_o["ev"]),
    ]


def t_quota(c: Ctx) -> list[dict]:
    bpm, wk, quota = c.m("builds_pm"), c.m("worker_pct"), c.m("quota_pct")
    lg = c.tools.logs("limitexceeded|could not place", c.region, c.since)
    ratio = bpm["peak"] / bpm["base"]
    return [
        _chk(f"build demand peaked at {ratio:.1f}x baseline", ratio >= 1.5, bpm["ev"]),
        _chk(f"builder workers peaked at {wk['peak']:.0f}% and vCPU quota use at {quota['peak']:.0f}%",
             wk["peak"] >= 85 or quota["peak"] >= 90, wk["ev"]),
        _chk(f"{lg['total']:,} log lines about quota limits or failed placement", lg["total"] > 0, lg["ev"], False),
    ]


def t_provider(c: Ctx) -> list[dict]:
    zones, api, bpm, wk = c.m("zones_up"), c.m("api_s"), c.m("builds_pm"), c.m("worker_pct")
    lg = c.tools.logs("insufficientinstancecapacity|provider unavailable|zone", c.region, c.since)
    ratio = api["peak"] / api["base"]
    return [
        _chk(f"placement zones up: lowest {zones['low']:.0f} of {zones['base']:.0f}; cloud API p95 peaked at {ratio:.0f}x baseline",
             zones["low"] < zones["base"] - 0.5 or ratio >= 8, api["ev"]),
        _chk(f"build demand is flat (peak {bpm['peak'] / bpm['base']:.1f}x baseline)", bpm["peak"] <= 1.3 * bpm["base"], bpm["ev"]),
        _chk(f"builder workers are idle-ish (peak {wk['peak']:.0f}%)", wk["peak"] < 70, wk["ev"]),
        _chk(f"{lg['total']:,} provider error log lines", lg["total"] > 0, lg["ev"], False),
    ]


def t_noisy(c: Ctx) -> list[dict]:
    orph, spin, fail = c.m("orphans"), c.m("spinup_min"), c.m("fail_pct")
    lg = c.tools.logs("teardown", c.region, c.since)
    th = ALERTS["noisy_alert"][2]
    return [
        _chk(f"expired-but-not-deleted ranges peaked at {orph['peak']:.0f} (alert threshold {th:g})", orph["peak"] >= th, orph["ev"]),
        _chk(f"builds stayed healthy: spin-up p95 peak {spin['peak']:.1f} min, failure ratio peak {fail['peak']:.2f}%",
             spin["peak"] < SLO_SPINUP_MIN and fail["peak"] < 1.0, spin["ev"]),
        _chk(f"the backlog is back to {orph['last']:.0f} on its own", orph["last"] < 5, orph["ev"]),
        _chk("a scheduled exercise had just ended and was tearing ranges down" if lg["hits"] else "no scheduled teardown found",
             bool(lg["hits"]), lg["ev"]),
    ]


def t_false_alarm(c: Ctx) -> list[dict]:
    probe, spin, fail = c.m("probe_ok"), c.m("spinup_min"), c.m("fail_pct")
    orph, api = c.m("orphans"), c.m("api_s")
    lg = c.tools.logs("401|key expired", c.region, c.since)
    return [
        _chk(f"canary range success low point {probe['low']:.0f}%", probe["low"] < 50, probe["ev"]),
        _chk(f"real builds healthy: spin-up p95 peak {spin['peak']:.1f} min, failure ratio peak {fail['peak']:.2f}%",
             spin["peak"] < SLO_SPINUP_MIN and fail["peak"] < 1.0, spin["ev"]),
        _chk(f"no internal signal moved (expired ranges peak {orph['peak']:.0f}, cloud API p95 peak {api['peak']:.1f} s)",
             orph["peak"] < 15 and api["peak"] < 3 * api["base"], orph["ev"]),
        _chk("the canary service account is being rejected: key expired" if lg["hits"] else "no canary auth errors",
             bool(lg["hits"]), lg["ev"]),
    ]


TESTS = {"bad_image": t_bad_image, "config_drift": t_config_drift, "quota_exhausted": t_quota,
         "provider_outage": t_provider, "noisy_alert": t_noisy, "false_alarm": t_false_alarm}


def _timeline(inc: Incident, fire: int) -> list[dict[str, Any]]:
    ev = [{"t": d["t"], "kind": "release", "text": f"image release {d['from']} to {d['to']} in {d['region']}"} for d in inc.deploys]
    ev += [{"t": e["t"], "kind": "config", "text": f"{e['what']} ({e['region']})"} for e in inc.config_events]
    ev.append({"t": fire, "kind": "alert", "text": f"alert {inc.alert['name']} fires in {inc.alert['region']}"})
    for e in ev:
        e["at"] = inc.clock(e["t"])
    return sorted(ev, key=lambda e: e["t"])


def investigate(inc: Incident) -> dict[str, Any]:
    c = Ctx(inc)
    if c.fire is None:
        return {"incident": inc.key, "verdict": "no_alert", "steps": [], "evidence": [], "recommendations": []}
    steps = []
    for h in ORDER:
        checks = TESTS[h](c)
        ok = all(k["ok"] for k in checks if k["required"])
        score = sum(k["ok"] for k in checks) / len(checks)
        steps.append({"hypothesis": h, "ask": ASK[h], "checks": checks, "confirmed": ok, "score": round(score, 2)})
    hit = sorted((s for s in steps if s["confirmed"]), key=lambda s: -s["score"])
    top = hit[0] if hit and (len(hit) == 1 or hit[0]["score"] > hit[1]["score"]) else None
    out: dict[str, Any] = {
        "incident": inc.key, "title": inc.title, "alert": {**inc.alert, "at": inc.clock(c.fire)},
        "slo": slo.summary(inc, c.region), "steps": steps, "timeline": _timeline(inc, c.fire),
    }
    if top is None:
        out.update(root_cause=None, verdict="escalate", recommendations=[], cites=[],
                   conclusion="No hypothesis is confirmed by the evidence. Escalate to a human with the checks above.")
    else:
        cls = top["hypothesis"]
        good = [k for k in top["checks"] if k["ok"]]
        query = " ".join(k["text"] for k in good) + " " + inc.alert["name"]
        recs = _recs(runbooks.INDEX.search(query, 3), cls)
        out.update(root_cause=cls, verdict=VERDICT[cls], recommendations=recs,
                   cites=sorted({k["ev"] for k in good}, key=lambda e: int(e[1:])),
                   conclusion=f"Root cause: {LABEL[cls]}. " + " ".join(f"{k['text'][0].upper()}{k['text'][1:]} [{k['ev']}]." for k in good))
    out["evidence"] = c.tools.evidence
    return out


def _recs(found: list[dict[str, Any]], cls: str) -> list[dict[str, Any]]:
    out = []
    for r in found[:2]:
        out.append({"runbook": r["id"], "title": r["title"], "step": r["text"].split(". ", 1)[-1].rstrip("."),
                    "action": r["action"], "mutating": r["action"] is not None, "score": r["score"]})
    if VERDICT[cls] == "no_action":
        out = [o for o in out if not o["mutating"]][:1]
    return out
