"""Release gate: labelled cases that must all end the way an underwriter says they should."""

from cyber_intake import agent
from cyber_intake.cases import CASES
from cyber_intake.store import Store

BASE = CASES["clean"]["email"]
EXPECTED = [
    ("clean", None, "awaiting_approval", set()),
    ("conflict", None, "needs_person", {"conflict_mfa"}),
    ("missing", None, "needs_person", {"missing_facts"}),
    ("authority", None, "needs_person", {"over_authority"}),
    ("injection", None, "awaiting_approval", set()),
    ("outage", None, "stopped", {"tool_down"}),
    ("clean", BASE.replace("$1 million limit", "$4 million limit"), "needs_person",
     {"over_authority"}),
    ("clean", BASE.replace("EDR is installed on every laptop and server.", ""),
     "needs_person", {"missing_facts"}),
    ("conflict", CASES["conflict"]["email"].replace(
        "MFA is enabled on all remote access.", "We do not have MFA yet."),
     "awaiting_approval", set()),
]


async def run(cross_check: bool = True) -> dict:
    rows = []
    for case_id, email, outcome, codes in EXPECTED:
        got = await agent.run_case(Store(), case_id, email, cross_check=cross_check)
        got_codes = {s["code"] for s in got["stops"]}
        rows.append({"case": CASES[case_id]["title"] + (" (variant)" if email else ""),
                     "expected": outcome, "got": got["outcome"],
                     "pass": got["outcome"] == outcome and got_codes == codes})
    passed = sum(r["pass"] for r in rows)
    return {"rows": rows, "passed": passed, "total": len(rows),
            "release": "allowed" if passed == len(rows) else "blocked"}
