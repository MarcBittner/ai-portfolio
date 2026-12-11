import math

from pilotdesk import engine, rules
from pilotdesk.data import REQUIRED, TECHNIQUES

GATE = {"precision": 0.9, "recall": 0.7}


def run() -> dict:
    sid = "eval"
    engine._sessions.pop(sid, None)
    maps = {}
    for src in REQUIRED:
        r = engine.onboard(sid, src, False, "")
        maps[src] = r["accepted"]
    bad = {src: not engine.bad_mapping(sid, src)["accepted"] for src in REQUIRED}
    rows = []
    for key, tpl in engine.TEMPLATES.items():
        tid = engine.REPORTS[key]["technique"]
        s = engine.session(sid)
        before = rules.backtest(engine.db(s, "holdout"), tpl, tid)
        t = engine.do_tune(sid, tpl, tid)
        h = t["holdout"]
        rows.append({"technique": tid, "name": TECHNIQUES[tid]["name"], "edits": t["edits"], "before_precision": before["precision"],
                     "before_alerts": before["alert_count"], "precision": h["precision"], "recall": h["recall"], "alerts": h["alert_count"]})
    ok = all(maps.values()) and all(bad.values()) and all(r["precision"] >= GATE["precision"] and r["recall"] >= GATE["recall"] for r in rows)
    return {"rows": rows, "mapping_accepted": maps, "wrong_mapping_refused": bad, "gate": GATE, "pass": ok,
            "mean_precision": round(math.fsum(r["precision"] for r in rows) / len(rows), 3),
            "mean_recall": round(math.fsum(r["recall"] for r in rows) / len(rows), 3)}


if __name__ == "__main__":
    import json
    res = run()
    print(json.dumps(res, indent=1))
    raise SystemExit(0 if res["pass"] else 1)
