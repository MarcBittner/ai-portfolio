"""Score a flow configuration on the labelled advisories and decide whether it may replace the one in service."""

from . import data, flow

BASELINE = flow.Config(retrieval="keyword", refang=True, evidence_check=False)
MIN_PRECISION = 0.9
MIN_IOC_RECALL = 0.95


def measure(cfg: flow.Config) -> dict:
    tp = fp = fn = ioc_hit = ioc_total = 0
    misses = []
    for n, case in enumerate(data.LABELLED, 1):
        a = flow.analyse(case["text"], cfg)
        got = {t["id"] for t in a["techniques"]}
        iocs = {i["value"] for i in a["iocs"] if not i["allowlisted"]}
        want = case["techniques"]
        tp += len(got & want)
        fp += len(got - want)
        fn += len(want - got)
        ioc_hit += len(iocs & case["iocs"])
        ioc_total += len(case["iocs"])
        if got != want or case["iocs"] - iocs:
            misses.append({"case": n, "text": case["text"], "missed": sorted(want - got), "unsupported": sorted(got - want),
                           "missed_indicators": sorted(case["iocs"] - iocs)})
    return {"config": cfg.label(), "cases": len(data.LABELLED), "precision": round(tp / (tp + fp), 3) if tp + fp else 0.0,
            "recall": round(tp / (tp + fn), 3) if tp + fn else 0.0, "ioc_recall": round(ioc_hit / ioc_total, 3),
            "unsupported": fp, "misses": misses}


def gate(cfg: flow.Config) -> dict:
    base, cand = measure(BASELINE), measure(cfg)
    checks = [
        {"name": "Technique recall not below the flow in service", "value": cand["recall"], "limit": base["recall"], "ok": cand["recall"] >= base["recall"]},
        {"name": f"Technique precision at least {MIN_PRECISION}", "value": cand["precision"], "limit": MIN_PRECISION, "ok": cand["precision"] >= MIN_PRECISION},
        {"name": f"Indicator recall at least {MIN_IOC_RECALL}", "value": cand["ioc_recall"], "limit": MIN_IOC_RECALL, "ok": cand["ioc_recall"] >= MIN_IOC_RECALL},
    ]
    return {"baseline": base, "candidate": cand, "checks": checks, "release": all(c["ok"] for c in checks)}
