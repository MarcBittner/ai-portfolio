"""One-command offline eval: python -m itgd.evaluation (exit 1 if the gate fails)."""
import copy
import json
import sys

from itgd import blast, drift, lifecycle, tokens
from itgd.tenant import BASELINE


def _clean() -> dict:
    return {"policies": copy.deepcopy(BASELINE["policies"]),
            "apps": {k: {kk: vv for kk, vv in v.items() if kk != "scim_exempt"} for k, v in copy.deepcopy(BASELINE["apps"]).items()},
            "nhi": {"svc-ci": {"kind": "api_token", "scopes": ["logs.read"], "owner": "it", "expires_days": 30},
                    "triage-bot": {"kind": "agent_grant", "scopes": ["users.read"], "owner": "security", "expires_days": 30}}}


def _case(name: str, mutate, gold: set[tuple[str, str]]) -> dict:
    live = _clean()
    mutate(live)
    return {"name": name, "live": live, "gold": gold}


def _set(path: list, value):
    def f(live):
        d = live
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = value
    return f


DRIFT_CASES = [
    _case("clean tenant", lambda t: None, set()),
    _case("sms added to default policy", _set(["policies", "pol-default", "allowed_factors"], ["webauthn", "push", "sms"]), {("D1", "pol-default")}),
    _case("admin device trust dropped", _set(["policies", "pol-admin", "device"], "any"), {("D1", "pol-admin")}),
    _case("session 72 hours", _set(["policies", "pol-default", "session_minutes"], 4320), {("D2", "pol-default")}),
    _case("app owner blank", _set(["apps", "crm", "owner"], None), {("D3", "app:crm")}),
    _case("SCIM off on erp", _set(["apps", "erp", "scim"], False), {("D4", "app:erp")}),
    _case("token without expiry", lambda t: t["nhi"].update({"svc-x": {"kind": "api_token", "scopes": ["logs.read"], "owner": "it", "expires_days": None}}), {("D5", "nhi:svc-x")}),
    _case("token 200 days", _set(["nhi", "svc-ci", "expires_days"], 200), {("D5", "nhi:svc-ci")}),
    _case("agent gets users.manage", _set(["nhi", "triage-bot", "scopes"], ["users.read", "users.manage"]), {("D6", "nhi:triage-bot")}),
    _case("orphan token", _set(["nhi", "svc-ci", "owner"], ""), {("D3", "nhi:svc-ci")}),
    _case("stricter session (benign)", _set(["policies", "pol-default", "session_minutes"], 480), set()),
    _case("push dropped from default (benign)", _set(["policies", "pol-default", "allowed_factors"], ["webauthn"]), set()),
    _case("owner team renamed (benign)", _set(["apps", "crm", "owner"], "revenue-ops"), set()),
    _case("scim enabled on exempt wiki (benign)", _set(["apps", "wiki", "scim"], True), set()),
    _case("token rotated to 89 days (benign)", _set(["nhi", "svc-ci", "expires_days"], 89), set()),
    _case("two faults at once", lambda t: (t["apps"]["crm"].update(owner=None), t["policies"]["pol-admin"].update(device="any")),
          {("D3", "app:crm"), ("D1", "pol-admin")}),
]


def _prf(tp: int, fp: int, fn: int) -> dict:
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": round(p, 3), "recall": round(r, 3)}


def eval_drift() -> dict:
    by_cls = {c: [0, 0, 0] for c in drift.CLASSES}
    nv = [0, 0, 0]
    misses = []
    for c in DRIFT_CASES:
        got = {(f["cls"], f["subject"]) for f in drift.detect(c["live"])}
        for cls in drift.CLASSES:
            g = {x for x in got if x[0] == cls}
            w = {x for x in c["gold"] if x[0] == cls}
            by_cls[cls][0] += len(g & w)
            by_cls[cls][1] += len(g - w)
            by_cls[cls][2] += len(w - g)
        if got != c["gold"]:
            misses.append({"case": c["name"], "got": sorted(got), "want": sorted(c["gold"])})
        ng = {s for s, _ in drift.naive_diff(c["live"])}
        ws = {s for _, s in c["gold"]}
        nv[0] += len(ng & ws)
        nv[1] += len(ng - ws)
        nv[2] += len(ws - ng)
    total = [sum(v[i] for v in by_cls.values()) for i in range(3)]
    return {"n": len(DRIFT_CASES), "overall": _prf(*total), "naive": _prf(*nv), "misses": misses,
            "by_class": {k: _prf(*v) | {"title": drift.CLASSES[k][0]} for k, v in by_cls.items()}}


def eval_tokens() -> dict:
    ok = nv = 0
    misses = []
    for sid, (_title, kind, raw, gold) in tokens.SAMPLES.items():
        got = tokens.diagnose(kind, raw)["cause"]
        ok += got == gold
        nv += tokens.naive(kind, raw) == gold
        if got != gold:
            misses.append({"id": sid, "got": got, "want": gold})
    n = len(tokens.SAMPLES)
    return {"n": n, "correct": ok, "accuracy": round(ok / n, 3), "naive_accuracy": round(nv / n, 3), "misses": misses}


LIFECYCLE_GOLD = {("joiner", "u13"), ("mover", "u05"), ("leaver", "u09"), ("orphan", "u14")}


def eval_lifecycle() -> dict:
    got = {(e["kind"], e["user"]) for e in lifecycle.reconcile()["events"]}
    return _prf(len(got & LIFECYCLE_GOLD), len(got - LIFECYCLE_GOLD), len(LIFECYCLE_GOLD - got)) | {
        "missed": sorted(LIFECYCLE_GOLD - got), "extra": sorted(got - LIFECYCLE_GOLD)}


BLAST_GOLD = {"c1": "stage", "c2": "stage", "c3": "allow", "c4": "block"}


def eval_blast() -> dict:
    got = {k: blast.simulate(k)["verdict"] for k in BLAST_GOLD}
    return {"n": len(got), "correct": sum(got[k] == v for k, v in BLAST_GOLD.items()), "got": got}


def evaluate() -> dict:
    d, t, lc, b = eval_drift(), eval_tokens(), eval_lifecycle(), eval_blast()
    metrics = {"drift_precision": d["overall"]["precision"], "drift_recall": d["overall"]["recall"],
               "token_accuracy": t["accuracy"], "lifecycle_recall": lc["recall"],
               "blast_verdicts": round(b["correct"] / b["n"], 3)}
    baseline = {k: 1.0 for k in metrics}
    return {"drift": d, "tokens": t, "lifecycle": lc, "blast": b, "metrics": metrics, "baseline": baseline,
            "gate": {"pass": all(metrics[k] >= baseline[k] for k in metrics)}}


if __name__ == "__main__":
    r = evaluate()
    print(json.dumps({"metrics": r["metrics"], "naive": {"drift": r["drift"]["naive"], "tokens": r["tokens"]["naive_accuracy"]},
                      "gate": r["gate"]}, indent=2))
    sys.exit(0 if r["gate"]["pass"] else 1)
