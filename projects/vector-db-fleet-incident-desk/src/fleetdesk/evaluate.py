"""Offline eval over the 8 labelled alert storms. `python -m fleetdesk.evaluate --check` is the regression gate."""
import json
import sys
from itertools import combinations
from pathlib import Path

from fleetdesk.analyze import correlate, correlate_changes, root_of
from fleetdesk.scenarios import STORMS

BASELINE = Path(__file__).parent / "baseline.json"


def _truth_label(alert) -> str:
    return f"noise-{alert.id}" if alert.truth == "noise" else alert.truth


def run() -> dict:
    per, pairs_tp, pairs_pred, pairs_true = {}, 0, 0, 0
    noise_total = noise_ok = real_total = real_wrongly_suppressed = n_alerts = n_inc = 0
    rows = []
    for st in STORMS:
        res = correlate(st)
        pred = {a: i["key"] for i in res["incidents"] for a in i["alerts"]}
        by_key = {i["key"]: i for i in res["incidents"]}
        n_alerts += len(st.alerts)
        n_inc += sum(1 for i in res["incidents"] if not i["suppressed"])
        for x, y in combinations(st.alerts, 2):
            same_t, same_p = _truth_label(x) == _truth_label(y), pred[x.id] == pred[y.id]
            pairs_tp += same_t and same_p
            pairs_true += same_t
            pairs_pred += same_p
        for a in st.alerts:
            sup = by_key[pred[a.id]]["suppressed"]
            if a.truth == "noise":
                noise_total += 1
                noise_ok += sup
            else:
                real_total += 1
                real_wrongly_suppressed += sup
        for tr in st.truth:
            ids = [a.id for a in st.alerts if a.truth == tr.key]
            keys = {pred[i] for i in ids}
            inc = by_key[max(keys, key=lambda k: sum(pred[i] == k for i in ids))]
            pure = len(keys) == 1 and len(inc["alerts"]) == len(ids)
            root = root_of(inc["cause"], inc["frontier"])["root"] or ""
            want = {c.id for c in st.changes if c.truth and c.cluster in tr.clusters}
            got = set(correlate_changes(st, inc["cause"], inc["clusters"], inc["t0"])["culprits"])
            row = {"storm": st.id, "truth": tr.cause, "cause": inc["cause"], "cause_ok": inc["cause"] == tr.cause,
                   "grouped_ok": pure, "root_ok": root == tr.root, "culprit_ok": got == want}
            rows.append(row)
            p = per.setdefault(tr.cause, {"n": 0, "grouped_ok": 0, "cause_ok": 0, "root_ok": 0, "culprit_ok": 0})
            p["n"] += 1
            for k in ("grouped_ok", "cause_ok", "root_ok", "culprit_ok"):
                p[k] += row[k]
    n = len(rows)
    return {"n": n, "storms": len(STORMS), "alerts": n_alerts, "incidents_paged_or_ticketed": n_inc, "per_class": per, "rows": rows,
            "overall": {"pair_precision": round(pairs_tp / pairs_pred, 4), "pair_recall": round(pairs_tp / pairs_true, 4),
                        "cause_accuracy": round(sum(r["cause_ok"] for r in rows) / n, 4),
                        "root_accuracy": round(sum(r["root_ok"] for r in rows) / n, 4),
                        "culprit_accuracy": round(sum(r["culprit_ok"] for r in rows) / n, 4),
                        "noise_suppressed": f"{noise_ok}/{noise_total}",
                        "real_alerts_wrongly_suppressed": real_wrongly_suppressed}}


def load_baseline() -> dict:
    return json.loads(BASELINE.read_text())


def check(result: dict, base: dict) -> list[str]:
    fails = []
    for k in ("pair_precision", "pair_recall", "cause_accuracy", "root_accuracy", "culprit_accuracy"):
        if result["overall"][k] < base["overall"][k]:
            fails.append(f"{k} {result['overall'][k]:.3f} < baseline {base['overall'][k]:.3f}")
    if result["overall"]["noise_suppressed"] != base["overall"]["noise_suppressed"]:
        fails.append("noise suppression changed")
    if result["overall"]["real_alerts_wrongly_suppressed"] > base["overall"]["real_alerts_wrongly_suppressed"]:
        fails.append("a real alert was suppressed")
    return fails


if __name__ == "__main__":
    res = run()
    print(f"{'true cause':22} n  grouped  cause  root  change")
    for c, p in sorted(res["per_class"].items()):
        print(f"{c:22} {p['n']}  {p['grouped_ok']}/{p['n']}      {p['cause_ok']}/{p['n']}    {p['root_ok']}/{p['n']}   {p['culprit_ok']}/{p['n']}")
    print(res["overall"])
    if "--check" in sys.argv:
        bad = check(res, load_baseline())
        print("GATE:", "FAIL " + "; ".join(bad) if bad else "PASS")
        sys.exit(1 if bad else 0)
    if "--write-baseline" in sys.argv:
        BASELINE.write_text(json.dumps({"overall": res["overall"]}, indent=1))
