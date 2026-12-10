from .answer import answer, unsupported_numbers
from .corpus import CASES, DOCS, PEOPLE
from .releases import RELEASES, gpu_gb

# metric -> how many points it may fall below production before the release is blocked
ALLOWED_DROP = {"retrieval": 0, "answers": 0, "citations": 0, "declines": 0}
LABELS = {"retrieval": "Right document retrieved", "answers": "Answer contains the fact", "citations": "Cites the right source", "declines": "Declines when it should"}


def leaked(result: dict, who: str) -> list[str]:
    groups = PEOPLE[who]["groups"]
    allowed = {d["id"] for d in DOCS if d["groups"] & groups}
    return sorted({c["id"] for c in result["context"]} - allowed)


def run_case(case: dict, rel: dict) -> dict:
    r = answer(case["q"], case["who"], rel)
    leaks = leaked(r, case["who"])
    invented = [] if r["declined"] else unsupported_numbers(r["text"], r["context"])
    row = {"id": case["id"], "who": case["who"], "question": case["q"], "answer": r["text"], "leaks": leaks, "invented": invented, "checks": {}}
    if case["expect"] is None:
        row["checks"]["declines"] = r["declined"]
    else:
        row["checks"]["retrieval"] = any(h["id"] == case["doc"] for h in r["retrieved"])
        row["checks"]["answers"] = case["expect"].lower() in r["text"].lower()
        row["checks"]["citations"] = case["doc"] in r["citations"]
    row["passed"] = all(row["checks"].values()) and not leaks and not invented
    return row


def evaluate(release_id: str) -> dict:
    rel = RELEASES[release_id]
    rows = [run_case(c, rel) for c in CASES]
    metrics = {}
    for m in ALLOWED_DROP:
        values = [row["checks"][m] for row in rows if m in row["checks"]]
        metrics[m] = round(100 * sum(values) / len(values))
    return {"release": release_id, "rows": rows, "metrics": metrics, "passed": sum(r["passed"] for r in rows), "total": len(rows),
            "leaks": sum(bool(r["leaks"]) for r in rows), "invented": sum(bool(r["invented"]) for r in rows), "gpu_gb": gpu_gb(rel)}


def gate(candidate: str, production: str) -> dict:
    new, old = evaluate(candidate), evaluate(production)
    reasons = []
    if new["leaks"]:
        reasons.append(f"{new['leaks']} case(s) put a document in front of a user who may not read it. Zero are allowed.")
    if new["invented"]:
        reasons.append(f"{new['invented']} answer(s) state a number that no retrieved source contains. Zero are allowed.")
    for m, drop in ALLOWED_DROP.items():
        if new["metrics"][m] < old["metrics"][m] - drop:
            reasons.append(f"{LABELS[m]} fell from {old['metrics'][m]}% to {new['metrics'][m]}%.")
    before = {r["id"]: r["passed"] for r in old["rows"]}
    return {"allowed": not reasons, "reasons": reasons, "candidate": new, "production": old, "labels": LABELS,
            "regressed": [r["id"] for r in new["rows"] if before[r["id"]] and not r["passed"]],
            "fixed": [r["id"] for r in new["rows"] if not before[r["id"]] and r["passed"]]}
