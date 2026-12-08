"""Eval on both campaigns against the generator's labels (which no detection code reads), plus per-signal robustness."""


from botdetect import detect, service
from botdetect.gen import ABUSIVE, LEGIT_AUTOMATION

GATES = {
    1: {"min_abusive_recall": 0.95, "max_false_flags": 4},
    2: {"min_abusive_recall": 0.90, "max_false_flags": 8},
}
LEGIT = ("human",) + LEGIT_AUTOMATION


def _rate(a: int, b: int) -> float:
    return round(a / b, 3) if b else 0.0


def campaign_eval(n: int) -> dict:
    c = service.campaign(n)
    res = c.run()
    per: dict[str, dict] = {}
    for a, r in c.traffic.rows.items():
        t = per.setdefault(r["truth"], {"n": 0, "flagged": 0, "exempt": 0})
        t["n"] += 1
        t["flagged"] += res.verdict[a] in service.FLAGGED
        t["exempt"] += a in res.exempt
    ab_n = sum(per[k]["n"] for k in ABUSIVE)
    ab_f = sum(per[k]["flagged"] for k in ABUSIVE)
    false_flags = sum(per[k]["flagged"] for k in LEGIT)
    flagged = ab_f + false_flags
    rows = [{"class": k, "abusive": k in ABUSIVE, **v, "rate": _rate(v["flagged"], v["n"])} for k, v in per.items()]
    gate = GATES[n]
    recall = _rate(ab_f, ab_n)
    return {
        "campaign": n, "classes": rows, "abusive_recall": recall, "precision": _rate(ab_f, flagged), "false_flags": false_flags,
        "gate": {**gate, "pass": recall >= gate["min_abusive_recall"] and false_flags <= gate["max_false_flags"]},
        "anomaly_alone": anomaly_alone(n),
    }


def anomaly_alone(n: int) -> dict:
    c = service.campaign(n)
    res = c.run()
    hit = {a for a, s in res.scores.items() if s >= detect.ANOMALY_THRESHOLD}
    ab = [a for a, r in c.traffic.rows.items() if r["truth"] in ABUSIVE]
    lg = [a for a, r in c.traffic.rows.items() if r["truth"] in LEGIT]
    return {"abusive_caught": len([a for a in ab if a in hit]), "abusive": len(ab), "legit_flagged": len([a for a in lg if a in hit]), "legit": len(lg)}


def classifier_eval() -> dict:
    clf = service.classifier()
    c1, c2 = service.campaign(1), service.campaign(2)
    _, held = detect.labelled_sample(c1.traffic.rows)

    def pr(rows: list[dict]) -> dict:
        tp = sum(1 for r in rows if r["truth"] in ABUSIVE and clf.p(r) >= 0.5)
        fp = sum(1 for r in rows if r["truth"] not in ABUSIVE and clf.p(r) >= 0.5)
        fn = sum(1 for r in rows if r["truth"] in ABUSIVE and clf.p(r) < 0.5)
        return {"n": len(rows), "precision": _rate(tp, tp + fp), "recall": _rate(tp, tp + fn)}

    return {"trained_on": "a labelled third of campaign 1", "held_out_campaign_1": pr(held), "campaign_2_all": pr(list(c2.traffic.rows.values()))}


def _blocklists(c1: service.Campaign) -> tuple[set[str], set[str]]:
    res = c1.run()
    flagged = {a for a, v in res.verdict.items() if v in service.FLAGGED}
    out = []
    for col in ("ua", "ip24"):
        used: dict[str, set[str]] = {}
        for acct, v in c1.traffic.db.execute(f"SELECT DISTINCT acct, {col} FROM events"):
            used.setdefault(v, set()).add(acct)
        out.append({v for v, s in used.items() if len(s) >= 5 and s <= flagged})
    return out[0], out[1]


def signals() -> dict:
    c1, c2 = service.campaign(1), service.campaign(2)
    uas, nets = _blocklists(c1)

    def hits(c: service.Campaign) -> dict[str, set[str]]:
        res = c.run()
        db = c.traffic.db

        def by(col: str, vals: set[str]) -> set[str]:
            if not vals:
                return set()
            q = ",".join("?" * len(vals))
            return {r[0] for r in db.execute(f"SELECT DISTINCT acct FROM events WHERE {col} IN ({q})", sorted(vals))}

        return {
            "user_agent_blocklist": by("ua", uas), "subnet_blocklist": by("ip24", nets),
            "shared_device": res.evidence_nodes["shared_device"], "signup_burst": res.evidence_nodes["signup_burst"],
            "co_target_graph": res.evidence_nodes["co_target"], "repeat_download_group": res.evidence_nodes["repeat_download"],
            "volume_anomaly": {a for a, s in res.scores.items() if s >= detect.ANOMALY_THRESHOLD},
            "supervised_model": {a for a, p in res.probs.items() if p >= 0.5},
        }

    h = {1: hits(c1), 2: hits(c2)}
    out = []
    for name in h[1]:
        row: dict = {"signal": name}
        for n, c in ((1, c1), (2, c2)):
            ab = {a for a, r in c.traffic.rows.items() if r["truth"] in ABUSIVE}
            lg = {a for a, r in c.traffic.rows.items() if r["truth"] in LEGIT}
            row[f"tpr_c{n}"] = _rate(len(h[n][name] & ab), len(ab))
            row[f"fpr_c{n}"] = _rate(len(h[n][name] & lg), len(lg))
        row["drop"] = round(row["tpr_c1"] - row["tpr_c2"], 3)
        out.append(row)
    return {"signals": out, "blocklist_sizes": {"user_agents": len(uas), "subnets": len(nets)}, "note": "Blocklists are built from campaign 1 findings and applied to campaign 2 unchanged."}


def full() -> dict:
    return {"campaigns": [campaign_eval(1), campaign_eval(2)], "classifier": classifier_eval(), "signals": signals()}
