"""The release gate: every client is scored separately and any one of them can block the change."""

from .data import CASES, CLIENTS
from .review import BASELINE, VERSIONS, review


def score(version: str, client: str | None = None) -> dict:
    tp = fp = fn = 0
    missed, noise = [], []
    for case in CASES:
        if client and case["client"] != client:
            continue
        got = {f["rule"] for f in review(case["text"], case["client"], version)}
        want = set(case["labels"])
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        missed += [{"case": case["id"], "title": case["title"], "rule": r} for r in sorted(want - got)]
        noise += [{"case": case["id"], "title": case["title"], "rule": r} for r in sorted(got - want)]
    return {"recall": tp / (tp + fn) if tp + fn else 1.0, "precision": tp / (tp + fp) if tp + fp else 1.0,
            "missed": missed, "false_alarms": noise}


def evaluate(candidate: str) -> dict:
    cfg = VERSIONS[candidate]
    clients = []
    for key, info in CLIENTS.items():
        before, after = score(BASELINE, key), score(candidate, key)
        known = {(m["case"], m["rule"]) for m in before["missed"]}
        new_misses = [m for m in after["missed"] if (m["case"], m["rule"]) not in known]
        reasons = [f"now misses {m['rule']} on {m['case']} ({m['title']})" for m in new_misses]
        if after["precision"] < before["precision"] - 1e-9:
            reasons.append("more false alarms than production")
        if cfg["provider"] not in info["providers"]:
            reasons.append(f"data-handling rules do not allow the {cfg['provider']} provider")
        clients.append({"client": key, "name": info["name"], "before": before, "after": after,
                        "new_misses": new_misses, "reasons": reasons, "passed": not reasons})
    return {"candidate": candidate, "provider": cfg["provider"], "cost_per_review": cfg["cost"],
            "baseline_cost": VERSIONS[BASELINE]["cost"],
            "overall": {"before": score(BASELINE), "after": score(candidate)},
            "clients": clients, "ship": all(c["passed"] for c in clients)}
