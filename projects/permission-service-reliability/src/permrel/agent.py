"""The investigator. It forms six hypotheses, tests each with read-only tools, and concludes only
what the evidence confirms. Code decides; the model is used afterwards to phrase the summary."""

from __future__ import annotations

from typing import Any

from . import runbooks, slo
from .telemetry import SLO_P99_MS, Incident
from .tools import Tools

LABEL = {
    "bad_deploy": "bad deploy", "saturation": "saturation", "dependency_failure": "datastore dependency failure",
    "noisy_alert": "noisy alert", "config_drift": "configuration drift", "false_alarm": "false alarm",
}
ORDER = ("bad_deploy", "config_drift", "saturation", "dependency_failure", "noisy_alert", "false_alarm")
ASK = {
    "bad_deploy": "A rollout caused it", "config_drift": "A hand-edited config caused it",
    "saturation": "Traffic exceeded capacity", "dependency_failure": "The datastore is failing",
    "noisy_alert": "The alert is real but harmless", "false_alarm": "The monitoring itself is wrong",
}
VERDICT = {"bad_deploy": "mitigate", "saturation": "mitigate", "dependency_failure": "mitigate",
           "config_drift": "mitigate", "noisy_alert": "tune_alert", "false_alarm": "no_action"}


class Ctx:
    def __init__(self, inc: Incident):
        self.inc, self.tools = inc, Tools(inc)
        self.region = inc.alert["region"]
        self.other = next(r for r in ("us-east", "eu-west") if r != self.region)
        self.fire = inc.alert["fired_at"]
        self.since = max(0, self.fire - 30)
        self._m: dict[tuple[str, str], dict[str, Any]] = {}

    def m(self, name: str, region: str | None = None) -> dict[str, Any]:
        k = (name, region or self.region)
        if k not in self._m:
            self._m[k] = self.tools.metric(name, k[1], self.since)
        return self._m[k]


def latest_change(c: Ctx) -> dict[str, Any]:
    """The change that most recently preceded the cache drop in the alerting region."""
    cache = c.m("cache_hit")
    ser = c.inc.series[("cache_hit", c.region)]
    onset = next((t for t in range(c.since, len(ser)) if ser[t] < cache["base"] - 10), c.fire)
    d = c.tools.deploys(c.since - 30, onset, c.region)
    cd = c.tools.config_diff(c.region)
    items = [(x["t"], "deploy", x, d["ev"]) for x in d["hits"]]
    items += [(x["t"], "config", x, cd["ev"]) for x in cd["events"]]
    best = max(items, key=lambda i: i[0]) if items else None
    return {"onset": onset, "best": best, "diff": cd["diff"], "dev": d["ev"], "cev": cd["ev"]}


def _chk(text: str, ok: bool, ev: str, required: bool = True) -> dict[str, Any]:
    return {"text": text, "ok": bool(ok), "ev": ev, "required": required}


def t_bad_deploy(c: Ctx) -> list[dict]:
    ch = latest_change(c)
    cache, rps, nodes = c.m("cache_hit"), c.m("rps"), c.m("ds_nodes_up")
    best = ch["best"]
    ok = best is not None and best[1] == "deploy"
    txt = (f"the last change before the cache drop at {c.inc.clock(ch['onset'])} was a deploy to {c.region} at "
           f"{c.inc.clock(best[0])} ({best[2]['from']} to {best[2]['to']})" if ok
           else f"the last change before the cache drop at {c.inc.clock(ch['onset'])} was not a deploy")
    return [
        _chk(txt, ok, ch["dev"]),
        _chk(f"dispatch cache hit ratio fell from {cache['base']:.0f}% to {cache['low']:.0f}%",
             cache["base"] - cache["low"] >= 20, cache["ev"]),
        _chk(f"request rate is not up (peak {rps['peak'] / rps['base']:.1f}x baseline)", rps["peak"] <= 1.3 * rps["base"], rps["ev"]),
        _chk(f"all datastore nodes up (lowest {nodes['low']:.0f})", nodes["low"] >= nodes["base"] - 0.5, nodes["ev"]),
    ]


def t_config_drift(c: Ctx) -> list[dict]:
    ch = latest_change(c)
    cache = c.m("cache_hit")
    p99o = c.m("p99_ms", c.other)
    key = ch["diff"][0] if ch["diff"] else None
    best = ch["best"]
    ok = best is not None and best[1] == "config"
    return [
        _chk(f"live config differs from git in {c.region}: {key['key']} declared {key['declared']}, live {key['live']}"
             if key else f"live config matches git in {c.region}", key is not None, ch["cev"]),
        _chk(f"the last change before the cache drop at {c.inc.clock(ch['onset'])} was the config edit at {c.inc.clock(best[0])}"
             if ok else f"the last change before the cache drop at {c.inc.clock(ch['onset'])} was not a config edit", ok, ch["cev"]),
        _chk(f"dispatch cache hit ratio fell from {cache['base']:.0f}% to {cache['low']:.0f}%",
             cache["base"] - cache["low"] >= 20, cache["ev"]),
        _chk(f"{c.other} is healthy (p99 peak {p99o['peak']:.0f} ms)", p99o["peak"] < SLO_P99_MS, p99o["ev"]),
    ]


def t_saturation(c: Ctx) -> list[dict]:
    rps, cpu, conn = c.m("rps"), c.m("cpu_pct"), c.m("conn_pct")
    lg = c.tools.logs("pool exhausted|deadline exceeded", c.region, c.since)
    ratio = rps["peak"] / rps["base"]
    return [
        _chk(f"request rate peaked at {ratio:.1f}x baseline", ratio >= 1.5, rps["ev"]),
        _chk(f"cpu peaked at {cpu['peak']:.0f}% and the datastore pool at {conn['peak']:.0f}%",
             cpu["peak"] >= 85 or conn["peak"] >= 90, cpu["ev"]),
        _chk(f"{lg['total']:,} log lines about pool exhaustion or deadlines", lg["total"] > 0, lg["ev"], False),
    ]


def t_dependency(c: Ctx) -> list[dict]:
    nodes, dsp, rps, cpu = c.m("ds_nodes_up"), c.m("ds_p99_ms"), c.m("rps"), c.m("cpu_pct")
    lg = c.tools.logs("datastore|quorum|unreachable", c.region, c.since)
    ratio = dsp["peak"] / dsp["base"]
    return [
        _chk(f"datastore nodes up: lowest {nodes['low']:.0f} of {nodes['base']:.0f}; query p99 peaked at {ratio:.0f}x baseline",
             nodes["low"] < nodes["base"] - 0.5 or ratio >= 8, dsp["ev"]),
        _chk(f"request rate is flat (peak {rps['peak'] / rps['base']:.1f}x baseline)", rps["peak"] <= 1.3 * rps["base"], rps["ev"]),
        _chk(f"service cpu is low (peak {cpu['peak']:.0f}%)", cpu["peak"] < 70, cpu["ev"]),
        _chk(f"{lg['total']:,} datastore error log lines", lg["total"] > 0, lg["ev"], False),
    ]


def t_noisy(c: Ctx) -> list[dict]:
    lag, p99, err = c.m("watch_lag_s"), c.m("p99_ms"), c.m("err_pct")
    lg = c.tools.logs("bulk", c.region, c.since)
    th = 5.0
    return [
        _chk(f"watch lag peaked at {lag['peak']:.0f} s (alert threshold {th:g} s)", lag["peak"] >= th, lag["ev"]),
        _chk(f"checks stayed healthy: p99 peak {p99['peak']:.0f} ms, error ratio peak {err['peak']:.2f}%",
             p99["peak"] < SLO_P99_MS and err["peak"] < 0.1, p99["ev"]),
        _chk(f"lag is back to {lag['last']:.1f} s on its own", lag["last"] < 2, lag["ev"]),
        _chk("a bulk relationship import was writing at the time" if lg["hits"] else "no bulk write found", bool(lg["hits"]), lg["ev"]),
    ]


def t_false_alarm(c: Ctx) -> list[dict]:
    can, p99, err = c.m("canary_ok"), c.m("p99_ms"), c.m("err_pct")
    lag, ds = c.m("watch_lag_s"), c.m("ds_p99_ms")
    lg = c.tools.logs("401|token expired", c.region, c.since)
    return [
        _chk(f"canary success low point {can['low']:.0f}%", can["low"] < 50, can["ev"]),
        _chk(f"real checks healthy: p99 peak {p99['peak']:.0f} ms, error ratio peak {err['peak']:.2f}%",
             p99["peak"] < SLO_P99_MS and err["peak"] < 0.1, p99["ev"]),
        _chk(f"no internal signal moved (watch lag peak {lag['peak']:.1f} s, datastore p99 peak {ds['peak']:.0f} ms)",
             lag["peak"] < 5 and ds["peak"] < 3 * ds["base"], lag["ev"]),
        _chk("the canary principal is being rejected: token expired" if lg["hits"] else "no canary auth errors", bool(lg["hits"]), lg["ev"]),
    ]


TESTS = {"bad_deploy": t_bad_deploy, "config_drift": t_config_drift, "saturation": t_saturation,
         "dependency_failure": t_dependency, "noisy_alert": t_noisy, "false_alarm": t_false_alarm}


def _timeline(inc: Incident, fire: int) -> list[dict[str, Any]]:
    ev = [{"t": d["t"], "kind": "deploy", "text": f"deploy {d['from']} to {d['to']} in {d['region']}"} for d in inc.deploys]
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
