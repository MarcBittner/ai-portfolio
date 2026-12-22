"""Promotion gate, scoring with reason codes, and the model risk memo. Code decides; nothing here calls a model to judge."""

import numpy as np

from . import data
from .build import fill, log_odds

REASONS = {
    "bureau_score": "Credit bureau score", "thin_file": "Limited credit history", "monthly_income": "Monthly income", "dti": "Debt-to-income ratio",
    "revolving_util": "Revolving credit utilisation", "inquiries_6m": "Recent credit inquiries", "avg_balance": "Average bank balance",
    "nsf_90d": "Insufficient-funds events in 90 days", "income_volatility": "Month-to-month income swings", "loan_amount": "Requested amount",
    "term_months": "Loan term", "zip_income_index": "ZIP income index",
}
POLICY = {"min_gini_lift": 0.02, "max_calibration_error_pts": 2.0, "min_air": 0.80, "max_score_psi": 0.10}


def gate(report: dict, candidate: str) -> dict:
    m, champ = report["models"][candidate], report["models"]["champion"]
    lift = round(m["gini"] - champ["gini"], 4)
    checks = [
        ("Ranks risk better than the champion (Gini lift, out of time)", lift, f">= {POLICY['min_gini_lift']}", lift >= POLICY["min_gini_lift"]),
        ("Calibrated (mean absolute gap by decile, points)", m["calibration_error_pts"], f"<= {POLICY['max_calibration_error_pts']}",
         m["calibration_error_pts"] <= POLICY["max_calibration_error_pts"]),
        ("Fair lending (adverse impact ratio at the cut-off)", m["adverse_impact_ratio"], f">= {POLICY['min_air']}", m["adverse_impact_ratio"] >= POLICY["min_air"]),
        ("Score stable since training (PSI)", m["score_psi"], f"<= {POLICY['max_score_psi']}", m["score_psi"] <= POLICY["max_score_psi"]),
    ]
    rows = [{"check": c, "value": v, "limit": lim, "passed": bool(ok)} for c, v, lim, ok in checks]
    failed = [r["check"] for r in rows if not r["passed"]]
    return {"candidate": candidate, "decision": "HOLD" if failed else "PROMOTE TO SHADOW", "checks": rows, "failed": failed}


def score(report: dict, models: dict, application: dict) -> dict:
    out = {}
    for name, m in models.items():
        feats = m["features"]
        x = np.array([[np.nan if application.get(f) is None else application[f] for f in feats]], dtype=float)
        if name == "champion":
            x = fill(x, feats)
            raw = m["model"].predict_proba(x)[:, 1]
            scaler, lr = m["model"][0], m["model"][1]
            contrib = (scaler.transform(x) * lr.coef_)[0]
        else:
            raw = m["model"].predict(x)
            contrib = m["model"].predict(x, pred_contrib=True)[0][:-1]
        pd_ = float(m["platt"].predict_proba(log_odds(raw))[0, 1])
        cut = report["models"][name]["cutoff"]
        top = [REASONS[feats[i]] for i in np.argsort(-contrib)[:4] if contrib[i] > 0]
        out[name] = {"pd_pct": round(100 * pd_, 2), "cutoff_pd_pct": round(100 * cut, 2), "decision": "approve" if pd_ <= cut else "decline", "reason_codes": top}
    return out


def shadow(report: dict, models: dict, candidate: str, n: int = 3000) -> dict:
    d = data.generate(n=n, seed=99)
    decisions = {}
    for name in ("champion", candidate):
        m = models[name]
        x = np.column_stack([d[f] for f in m["features"]]).astype(float)
        raw = m["model"].predict_proba(fill(x, m["features"]))[:, 1] if name == "champion" else m["model"].predict(x)
        decisions[name] = m["platt"].predict_proba(log_odds(raw))[:, 1] <= report["models"][name]["cutoff"]
    a, b = decisions["champion"], decisions[candidate]
    return {"applications": n, "champion_approves": int(a.sum()), "candidate_approves": int(b.sum()), "agree_pct": round(100 * float((a == b).mean()), 1),
            "candidate_only": int((b & ~a).sum()), "champion_only": int((a & ~b).sum()), "customer_impact": "none: the champion still makes every decision"}


def memo(report: dict, candidate: str) -> str:
    g, m, c, s = gate(report, candidate), report["models"][candidate], report["models"]["champion"], report["splits"]
    lines = [f"# Model review: {m['label']}", "", f"Decision: {g['decision']}", "",
             f"Data: {report['loans']:,} synthetic loans. Trained {s['train'][0]} to {s['train'][1]}, calibrated {s['calibration'][0]} to {s['calibration'][1]}, "
             f"tested out of time {s['out_of_time'][0]} to {s['out_of_time'][1]} ({s['out_of_time_loans']:,} loans).", "",
             f"At a {report['target_bad_rate_pct']:.0f}% target bad rate: approval {m['approval_rate_pct']}% (champion {c['approval_rate_pct']}%), "
             f"Gini {m['gini']} (champion {c['gini']}), KS {m['ks']} (champion {c['ks']}).", "",
             "| Check | Value | Limit | Result |", "|---|---|---|---|"]
    lines += [f"| {r['check']} | {r['value']} | {r['limit']} | {'pass' if r['passed'] else 'FAIL'} |" for r in g["checks"]]
    lines += ["", f"Features: {', '.join(m['features'])}. The protected attribute is never an input.", "",
              "Open for human review: reject inference is not modelled, so performance on declined applicants is unknown."]
    return "\n".join(lines) + "\n"
