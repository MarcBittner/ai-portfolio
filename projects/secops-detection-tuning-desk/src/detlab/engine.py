import hashlib
import json

from detlab import draft as drafter
from detlab import rules, store, triage, tune
from detlab.telemetry import THREATS, replay

TRAIN_SEED, HOLDOUT_SEED = 1, 11
SAMPLES = [
    {"id": "noisy", "label": "Too noisy: every failed sign-in, per account, per hour",
     "threat": "credential_stuffing",
     "rule": {"source": "auth", "where": [{"field": "outcome", "op": "eq", "value": "failure"}],
              "group_by": "actor", "window_s": 3600, "min_count": 1}},
    {"id": "payload", "label": "Reads request content (refused: PII)", "threat": "service_key_exfil",
     "rule": {"source": "api_gw", "where": [{"field": "payload", "op": "eq", "value": "service_role"}],
              "group_by": "ip", "window_s": 600, "min_count": 3}},
    {"id": "key", "label": "Peeks at the answer key (refused)", "threat": "signup_abuse",
     "rule": {"source": "auth", "where": [{"field": "truth", "op": "ne", "value": ""}],
              "group_by": "ip", "window_s": 600, "min_count": 1}},
]


def threats() -> list[dict]:
    rp = replay(TRAIN_SEED)
    out = []
    for tid, t in THREATS.items():
        d = store.DETECTIONS.get(tid, {})
        out.append({"id": tid, "title": t["title"], "text": t["text"], "source": t["source"],
                    "incidents": sum(1 for k in rp.incidents if k.startswith(tid + "-")),
                    "status": d.get("status", "none"), "holdout": d.get("holdout")})
    return out


def overview() -> dict:
    rp = replay(TRAIN_SEED)
    by_src: dict[str, int] = {}
    for (s,) in rp.con.execute("SELECT source FROM events"):
        by_src[s] = by_src.get(s, 0) + 1
    return {"events": rp.total, "sources": by_src, "incidents": len(rp.incidents),
            "decoy_groups": len(rp.decoys), "alert_cap": rules.MAX_ALERTS_PER_DAY, "samples": SAMPLES}


def _rp(which: str):
    return replay(HOLDOUT_SEED if which == "holdout" else TRAIN_SEED)


def backtest(rule: dict, threat: str | None, which: str) -> dict:
    v = rules.validate(rule)
    if v:
        store.bump("refused")
        store.audit("refused", reason=v[0])
        return {"violations": v}
    store.bump("backtests")
    bt = rules.backtest(rule, _rp(which), threat if threat in THREATS else None)
    bt["alert_list"] = [{k: x for k, x in a.items() if k != "events"} | {"n_events": len(a["events"]), "idx": i}
                        for i, a in enumerate(bt["alert_list"])][:60]
    return {"violations": [], "replay": which, "sql": rules.show_sql(rule), "result": bt}


def do_tune(rule: dict, threat: str) -> dict:
    v = rules.validate(rule)
    if v or threat not in THREATS:
        return {"violations": v or ["unknown threat"]}
    store.bump("tunes")
    res = tune.tune(rule, threat, _rp("train"))
    hold = rules.summary(rules.backtest(res["rule"], _rp("holdout"), threat))
    hold_before = rules.summary(rules.backtest(rules.normalise(rule), _rp("holdout"), threat))
    store.audit("tune", threat=threat, steps=len(res["steps"]), holdout_precision=hold["precision"])
    return {"violations": [], **res, "sql": rules.show_sql(res["rule"]), "holdout_before": hold_before,
            "holdout_after": hold}


def propose(rule: dict, threat: str) -> dict:
    rule = rules.normalise(rule)
    v = rules.validate(rule)
    pid = f"p-{threat}-{hashlib.sha1(json.dumps(rule, sort_keys=True).encode()).hexdigest()[:6]}"
    hold = rules.summary(rules.backtest(rule, _rp("holdout"), threat)) if not v else None
    p = {"id": pid, "threat": threat, "rule": rule, "violations": v, "holdout": hold, "status": "proposed",
         "sql": rules.show_sql(rule) if not v else ""}
    store.bump("proposals")
    with store._lock:
        store.PROPOSALS[pid] = p
    store.audit("propose", proposal=pid, violations=len(v))
    return p


def decide(pid: str, approve: bool) -> tuple[dict | None, str]:
    with store._lock:
        p = store.PROPOSALS.get(pid)
        if not p:
            return None, "unknown proposal"
        if p["status"] != "proposed":
            return None, f"proposal is already {p['status']}"
        if approve and p["violations"]:
            store.bump("refused")
            store.audit("refused", proposal=pid, reason=p["violations"][0])
            return None, "guard: " + p["violations"][0]
        p["status"] = "approved" if approve else "rejected"
    store.audit("approve" if approve else "reject", proposal=pid)
    return p, ""


def apply(pid: str) -> tuple[dict | None, str]:
    with store._lock:
        p = store.PROPOSALS.get(pid)
        if not p:
            return None, "unknown proposal"
        if p["status"] != "approved":
            return None, f"apply requires an approved proposal (status is {p['status']})"
        hold = p["holdout"]
        killed = hold["alerts"] > rules.MAX_ALERTS_PER_DAY
        p["status"] = "killed" if killed else "shadow"
        if killed:
            p["note"] = (f"Kill switch: {hold['alerts']} alerts in 24 h exceeds the cap of {rules.MAX_ALERTS_PER_DAY}. "
                         "The detection was disabled and nothing was paged.")
            store.bump("kill_switch")
            store.audit("kill_switch", proposal=pid, alerts=hold["alerts"], cap=rules.MAX_ALERTS_PER_DAY)
        else:
            p["note"] = (f"Running in shadow mode: {hold['alerts']} alerts per day, precision {hold['precision']}, "
                         "recall " + str(hold["recall"]) + ". Alerts are recorded, nobody is paged.")
            store.bump("shadow_deploys")
            store.audit("shadow_deploy", proposal=pid, alerts=hold["alerts"])
        store.DETECTIONS[p["threat"]] = {"status": p["status"], "holdout": hold, "rule": p["rule"]}
    return p, ""


def do_triage(rule: dict, threat: str, idx: int, which: str, use_model: bool, bad: bool, visitor: str) -> dict | None:
    if rules.validate(rule) or threat not in THREATS:
        return None
    rp = _rp(which)
    alerts = rules.run(rule, rp)
    if not 0 <= idx < len(alerts):
        return None
    return triage.explain(alerts[idx], rp, threat, use_model, bad, visitor)


def draft(threat_id: str | None, text: str, use_model: bool, visitor: str) -> dict:
    store.bump("drafts")
    res = drafter.draft(threat_id, text, use_model, visitor)
    if res.get("tier") not in ("none", "unconfigured", None):
        store.bump("model_calls")
    if res.get("rejected"):
        store.bump("model_rejected")
    if "threat" in res:
        store.DETECTIONS.setdefault(res["threat"], {"status": "drafted", "holdout": None, "rule": res["rule"]})
        store.audit("draft", threat=res["threat"], source=res["answer_source"], tier=res["tier"])
    return res
