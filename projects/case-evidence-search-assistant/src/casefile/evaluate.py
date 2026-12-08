"""Labelled answer key, per-document-type recall, abstention false positives, regression gate.

Runs offline and is deterministic: the same code gives the same digest every time.
"""

import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

from casefile.answer import answer, claim_is_valid
from casefile.corpus import DOC_BY_ID
from casefile.index import CaseIndex

# (question, acceptable "doc:page" evidence, substring the claim must contain); () = must abstain
KEY: list[tuple[str, tuple[str, ...], str]] = [
    ("When did the alarm first trigger?", ("RPT-1S:1",), "21:47"),
    ("What did the neighbor see in the alley?", ("RPT-1:2",), "grey van"),
    ("What vehicle was parked in the alley?", ("RPT-1:2", "TRN-1:1"), "grey van"),
    ("Who is the van registered to?", ("SCN-1:1",), "registered to the shop"),
    ("Was the DNA from the cigarette butt matched?", ("LAB-1:1",), "pending"),
    ("What size is the van tire?", ("LAB-1:1",), "225/75R16"),
    ("When was the victim pronounced deceased?", ("CAD-1:1", "RPT-1:1"), "22:36"),
    ("Where was the handset near Mill Street?", ("REC-1:1",), "21:31"),
    ("What marks were on the back door?", ("BWC-1:1",), "pry marks"),
    ("Who was the driver of record?", ("SCN-1:1",), "Jon Stroud"),
    ("What was recovered from the alley behind the building?", ("RPT-1:1",), "pry bar"),
    ("Who did the witness think the van belonged to?", ("TRN-1:2",), "plumbing supply"),
    ("Whose fingerprint was on the pry bar?", ("LAB-1:1",), "matched no one"),
    ("What was the suspect's blood alcohol level?", (), ""),
    ("Where was the suspect's phone at 23:00?", (), ""),
    ("Did the victim have a prior criminal record?", (), ""),
    ("Which weapon was used in the shooting?", (), ""),
]
BASELINE = Path(__file__).with_name("eval_baseline.json")


def run(idx: CaseIndex | None = None) -> dict:
    idx = idx or CaseIndex()
    by_type: dict[str, dict] = defaultdict(lambda: {"n": 0, "hit": 0})
    rows, claims_total, claims_valid, fp = [], 0, 0, 0
    unans = 0
    for q, gold, needle in KEY:
        res = answer(idx, q)
        for c in res["claims"]:
            claims_total += 1
            claims_valid += claim_is_valid(idx, c)
        if not gold:
            unans += 1
            ok = res["status"] == "abstained"
            fp += not ok
            by_type["(unanswerable)"]["n"] += 1
            by_type["(unanswerable)"]["hit"] += ok
        else:
            t = DOC_BY_ID[gold[0].split(":")[0]].type
            ok = any(f"{c['doc']}:{c['page']}" in gold and needle.lower() in c["text"].lower()
                     for c in res["claims"])
            by_type[t]["n"] += 1
            by_type[t]["hit"] += ok
        rows.append({"question": q, "expected": ", ".join(gold) or "abstain", "ok": ok,
                     "got": [f"{c['doc']} p{c['page']}" for c in res["claims"]] or ["abstain"]})
    per_type = {t: {**v, "recall": round(v["hit"] / v["n"], 3)} for t, v in sorted(by_type.items())}
    answerable = len(KEY) - unans
    hits = sum(v["hit"] for t, v in by_type.items() if t != "(unanswerable)")
    out = {
        "questions": len(KEY), "answerable": answerable, "unanswerable": unans,
        "recall": round(hits / answerable, 3),
        "false_positive_rate": round(fp / unans, 3),
        "citation_valid_rate": round(claims_valid / claims_total, 3) if claims_total else 1.0,
        "per_type": per_type, "rows": rows,
    }
    out["digest"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()[:16]
    out["gate"] = gate(out)
    return out


def gate(result: dict) -> dict:
    base = json.loads(BASELINE.read_text())
    fails = []
    if result["recall"] < base["recall"]:
        fails.append(f"recall {result['recall']} < baseline {base['recall']}")
    if result["false_positive_rate"] > base["false_positive_rate"]:
        fails.append(f"false positives {result['false_positive_rate']} > {base['false_positive_rate']}")
    if result["citation_valid_rate"] < 1.0:
        fails.append("a claim cites text that is not on the page")
    for t, floor in base["per_type_recall"].items():
        if result["per_type"].get(t, {}).get("recall", 0) < floor:
            fails.append(f"{t} recall below {floor}")
    return {"passed": not fails, "failures": fails, "baseline": base}


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: v for k, v in r.items() if k != "rows"}, indent=2))
    sys.exit(0 if r["gate"]["passed"] else 1)
