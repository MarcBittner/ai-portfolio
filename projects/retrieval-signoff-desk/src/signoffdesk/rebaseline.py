"""End of Phase 1: inventoried content against the volumes the design assumed."""

DESIGN = [
    {"source": "Support Knowledge site", "documents": 12000, "gigabytes": 18},
    {"source": "Billing Operations site", "documents": 3000, "gigabytes": 4},
    {"source": "Teams channel files", "documents": 6000, "gigabytes": 9},
    {"source": "Compliance site", "documents": 800, "gigabytes": 2},
]
EXAMPLE = [
    {"source": "Support Knowledge site", "documents": 12600, "gigabytes": 19, "without_access_groups": 0},
    {"source": "Billing Operations site", "documents": 3100, "gigabytes": 4, "without_access_groups": 0},
    {"source": "Teams channel files", "documents": 9400, "gigabytes": 22, "without_access_groups": 310},
    {"source": "Compliance site", "documents": 790, "gigabytes": 2, "without_access_groups": 0},
]
THRESHOLD = 15


def check(rows, threshold=THRESHOLD):
    found = {r["source"]: r for r in rows}
    out = []
    for d in DESIGN:
        r = found.get(d["source"])
        if r is None:
            out.append({"source": d["source"], "verdict": "change control", "reasons": ["Not inventoried."]})
            continue
        reasons = []
        for key in ("documents", "gigabytes"):
            delta = round(100 * (r[key] - d[key]) / d[key])
            if abs(delta) > threshold:
                reasons.append(f"{key.capitalize()} {delta:+d}% against design (limit {threshold}%).")
        if r.get("without_access_groups", 0):
            reasons.append(f"{r['without_access_groups']} documents have no access group and would be hidden from all.")
        out.append({"source": d["source"], "verdict": "change control" if reasons else "within design", "reasons": reasons})
    for name in found.keys() - {d["source"] for d in DESIGN}:
        out.append({"source": name, "verdict": "change control", "reasons": ["Source is not in the design."]})
    return out
