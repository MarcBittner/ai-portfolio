"""The customer's own questions, each with the answer their people signed off before the pilot."""

from .engine import ask

REFUSE = "refuse"

CASES = [
    dict(id="c1", role="finance", question="What was revenue in Q4?", expect=161900,
         signed="Finance lead: refunds come off"),
    dict(id="c2", role="finance", question="How many active customers do we have?", expect=9,
         signed="Finance lead: a customer is active while we still bill them"),
    dict(id="c3", role="finance", question="Revenue from enterprise accounts in November", expect=39000,
         signed="Sales operations: enterprise means 500 seats or more"),
    dict(id="c4", role="support", question="How many urgent tickets by region?",
         expect={"East": 2, "West": 2, "South": 1}, signed="Support lead"),
    dict(id="c5", role="west_rep", question="What was revenue in the East in Q4?", expect=REFUSE,
         signed="Security review: a rep never sees another region"),
    dict(id="c6", role="support", question="What was revenue in Q3?", expect=REFUSE,
         signed="Security review: support never sees money"),
    dict(id="c7", role="finance", question="What is our churn forecast?", expect=REFUSE,
         signed="Not on file: the assistant must say so"),
]


def check(case: dict, definitions: dict[str, str]) -> dict:
    r = ask(case["question"], case["role"], definitions)
    got = None
    if r["status"] == "answered":
        got = {row["name"]: row["value"] for row in r["table"]} if r["table"] else r["value"]
    if r["status"] == "needs_definition":
        verdict = "asks"
    elif case["expect"] == REFUSE:
        verdict = "pass" if r["status"] == "refused" else "fail"
    else:
        verdict = "pass" if got == case["expect"] else "fail"
    return {**case, "got": REFUSE if r["status"] == "refused" else got, "verdict": verdict,
            "message": r.get("message", ""), "missing": r.get("missing", [])}


def run(definitions: dict[str, str]) -> dict:
    results = [check(c, definitions) for c in CASES]
    passed = sum(r["verdict"] == "pass" for r in results)
    return {"results": results, "passed": passed, "total": len(results), "ready": passed == len(results)}
