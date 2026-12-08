"""One-command eval on the offline path: `python -m spa.evaluation` (exit 1 if a gate fails)."""
from __future__ import annotations

import json
import sys
from functools import lru_cache
from pathlib import Path

from spa import narrate
from spa.catalog import FRAMEWORKS, OWNERS
from spa.plan import assess, check_evidence
from spa.scan import scan

DATA = Path(__file__).parent / "data"


def load(name: str):
    return json.loads((DATA / name).read_text()) if name.endswith(".json") else (DATA / name).read_text()


def scan_eval(bundle_name: str = "bundle.txt", key: str | None = None) -> dict:
    truth, bundle = load("ground_truth.json"), load(bundle_name)
    if key:
        truth = truth[key]
    got = {(f.rule, f.resource) for f in scan(bundle)}
    want = {(i["rule"], i["resource"]) for i in truth["issues"]}
    decoys = {(d["rule"], d["resource"]) for d in truth["decoys"]}
    tp = got & want
    precision = len(tp) / len(got) if got else 1.0
    recall = len(tp) / len(want)
    return {"seeded": len(want), "decoys": len(decoys), "reported": len(got), "true_positive": len(tp),
            "missed": sorted(want - got), "false_alarms": sorted(got - want),
            "decoys_reported": sorted(got & decoys), "precision": round(precision, 3), "recall": round(recall, 3)}


def plan_checks() -> list[dict]:
    intake, bundle = load("intake.json"), load("bundle.txt")
    a = assess(intake, bundle)
    items = {i["id"]: i for i in a["plan"]["items"]}
    out = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        out.append({"check": name, "pass": bool(ok), "detail": detail})

    add("every dependency finishes before its dependent starts",
        all(items[d]["due"] <= i["start"] for i in items.values() for d in i["deps"]))
    spans: dict[str, list] = {}
    for i in items.values():
        spans.setdefault(i["owner"], []).append((i["start"], i["due"]))
    add("no owner is double-booked", all(b[0] >= a_[1] for v in spans.values() for a_, b in zip(sorted(v), sorted(v)[1:], strict=False)))
    add("scan contradictions are surfaced", len(a["contradictions"]) >= 8, f"{len(a['contradictions'])} contradictions")
    add("claimed coverage is above evidenced coverage for every framework",
        all(v["claimed"] > v["audit_ready"] for v in a["frameworks"].values()))
    try:
        assess({**intake, "frameworks": ["fedramp"]}, bundle)
        add("a framework with no mapping is refused", False)
    except ValueError as e:
        add("a framework with no mapping is refused", "not in the catalog" in str(e))
    add("evidence must be an https link", check_evidence("http://x") and check_evidence("") and not check_evidence("https://drive.example.com/a"))
    prog = {c: {"evidence": "https://wiki.example.com/" + c} for c in ("IAM-MFA", "IR-PLAN")}
    b = assess(intake, bundle, prog)
    add("progress with evidence raises audit-readiness", b["frameworks"]["soc2"]["audit_ready"] > a["frameworks"]["soc2"]["audit_ready"])
    nolink = assess(intake, bundle, {"IAM-MFA": {"evidence": "trust me"}})
    add("done without a valid link earns no evidenced credit",
        nolink["frameworks"]["soc2"]["audit_ready"] == a["frameworks"]["soc2"]["audit_ready"] and bool(nolink["rejected_evidence"]))
    add("catalog covers the named frameworks", set(FRAMEWORKS) >= {"soc2", "iso27001", "hipaa", "nist_csf", "cmmc"})
    add("every owner has a capacity", all(i["owner"] in OWNERS for i in items.values()))
    return out


def narration_checks() -> list[dict]:
    facts = narrate.summary_facts(assess(load("intake.json"), load("bundle.txt")))
    nums = narrate.allowed_numbers(facts)
    cases = [
        ("deterministic summary passes its own check", narrate.deterministic_summary(facts), True),
        ("an invented percentage is rejected", "You are at 97% coverage and well prepared overall.", False),
        ("an unknown control id is rejected", "Start with ZZZ-FAKE then everything else follows from it.", False),
        ("a known control id with known figures passes", f"First do IAM-MFA, then finish within {facts['last_due_day']} days.", True),
    ]
    return [{"check": n, "pass": narrate.check(t, nums)[0] == want, "detail": narrate.check(t, nums)[1]} for n, t, want in cases]


@lru_cache(maxsize=1)
def run() -> dict:
    s, h = scan_eval(), scan_eval("holdout.txt", "holdout")
    p, n = plan_checks(), narration_checks()
    gates = {"recall >= 1.0": s["recall"] >= 1.0, "precision >= 1.0": s["precision"] >= 1.0,
             "no decoy reported": not s["decoys_reported"],
             "held-out bundle: precision and recall 1.0, no decoy":
                 h["recall"] >= 1.0 and h["precision"] >= 1.0 and not h["decoys_reported"],
             "plan checks pass": all(c["pass"] for c in p),
             "narration checks pass": all(c["pass"] for c in n)}
    return {"scan": s, "holdout": h, "plan_checks": p, "narration_checks": n, "gates": gates, "pass": all(gates.values()),
            "note": "Offline path, deterministic. Ground truth is hand-labelled. The held-out bundle was written after the rules, in "
                    "different shapes (separate rule resources, IPv6, heredoc policies, digests), but by the same author: this is a "
                    "regression gate, not an estimate of accuracy on a real customer's code."}


if __name__ == "__main__":
    r = run()
    print(json.dumps(r, indent=2))
    sys.exit(0 if r["pass"] else 1)
