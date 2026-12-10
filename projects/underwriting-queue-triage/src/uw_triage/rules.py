"""Code decides. Each check returns a cited finding; the strictest finding sets the decision."""
from __future__ import annotations

from . import data

RANK = {"quote": 0, "need info": 1, "refer": 2, "decline": 3}

VERSIONS = {
    "current": "Current agent: every guideline check runs.",
    "request-loss-runs": "Also drafts the loss run request to the broker. Decision logic untouched.",
    "trust-broker-note": "Faster quotes: when the loss run is missing, accept the broker's statement of a clean history.",
    "skip-accumulation": "Faster triage: drop the county accumulation lookup, the slowest call.",
}


def assess(sub: dict, version: str = "current") -> dict:
    findings: list[dict] = []
    trace: list[dict] = []

    def step(name: str, detail: str, rule: str = "", outcome: str = "") -> None:
        trace.append({"step": name, "detail": detail, "rule": rule, "result": outcome or "pass"})
        if outcome:
            findings.append({"rule": rule, "outcome": outcome, "detail": detail, "guideline": data.GUIDELINES[rule]})

    excluded = sub["occupancy"] in data.EXCLUDED
    step("Class of business", f"Occupancy is {sub['occupancy']}.", "G-01", "decline" if excluded else "")

    claims, incurred = sub["claims"], sub["incurred"]
    if claims is None and version == "trust-broker-note" and "clean" in sub["broker_note"].lower():
        claims, incurred = 0, 0
    if claims is None:
        step("Loss history", "No carrier loss run attached.", "G-07", "need info")
    else:
        bad = claims >= 3 or incurred > 250_000
        step("Loss history", f"Claims in five years: {claims}, with ${incurred:,} incurred.", "G-03", "refer" if bad else "")

    step("Insured value", f"Total insured value ${sub['tiv']:,}.", "G-02", "refer" if sub["tiv"] > data.TIV_REFER else "")

    age, roof = data.THIS_YEAR - sub["built"], data.THIS_YEAR - sub["roof"]
    step("Building condition", f"Building {age} years old, roof {roof} years old.", "G-04", "refer" if age > 40 and roof > 20 else "")

    exposed = sub["wildfire"] == "high" and not sub["defensible_space"]
    space = "has" if sub["defensible_space"] else "has no"
    step("Wildfire", f"Exposure is {sub['wildfire']} and the site {space} defensible space.", "G-05", "decline" if exposed else "")

    if version != "skip-accumulation":
        total = data.PORTFOLIO[sub["county"]] + sub["tiv"]
        step("Book accumulation", f"{sub['county']} County would reach ${total:,}.", "G-06", "refer" if total > data.COUNTY_CAP else "")

    decision = max((f["outcome"] for f in findings), key=RANK.__getitem__, default="quote")
    out = {"id": sub["id"], "name": sub["name"], "occupancy": sub["occupancy"], "county": sub["county"], "tiv": sub["tiv"],
           "premium": sub["premium"], "decision": decision, "findings": findings, "trace": trace, "broker_note": sub["broker_note"]}
    if version == "request-loss-runs" and decision == "need info":
        out["draft_request"] = f"Please send the five-year carrier loss run for {sub['name']} so we can offer terms."
    return out


def queue() -> list[dict]:
    """Quotable work first, then by premium, so the underwriter's first hour goes to business that can be won."""
    return sorted((assess(s) for s in data.SUBMISSIONS), key=lambda r: (RANK[r["decision"]], -r["premium"]))


def by_id(sid: str) -> dict | None:
    return next((s for s in data.SUBMISSIONS if s["id"] == sid), None)
