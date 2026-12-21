"""Scope a proof of concept for the recommended architecture and hand it to Solutions Engineers."""
from __future__ import annotations

from . import discovery, tradestudy
from .catalog import CANDIDATES


def build(notes: str, weights: dict | None = None) -> dict:
    d = discovery.parse(notes)
    c = d["constraints"]
    w = {**d["weights"], **(weights or {})}
    study = tradestudy.run(c, w)
    best = next(r for r in study["ranked"] if r["id"] == study["recommended"])
    cand = next(x for x in CANDIDATES if x["id"] == best["id"])
    window = int(c["weeks"]) if c["weeks"] else cand["weeks"]
    poc_weeks = min(window, max(4, round(cand["weeks"] * 0.5)))
    src = c["source_language"] or "the reference implementation"
    success = [f"Outputs match {src} reference vectors within an agreed tolerance on {{N}} recorded scenarios (tolerance set in week 1, signed by the customer)."]
    if c["latency_ms"]:
        success.append(f"p99 end-to-end latency at most {c['latency_ms']:g} ms on the target hardware, measured over a 1-hour soak.")
    if c["power_w"]:
        success.append(f"Sustained power at most {c['power_w']:g} W at the thermal limit.")
    if c["certification"]:
        success.append(f"A traceability matrix from each requirement to a test, in the form the {c['certification']} auditor expects.")
    success.append("The customer's decision maker can read one page that states what was shown, what was not, and the cost to go further.")
    success = [s.replace("{N}", "20") for s in success]
    spikes = [{"question": u, "owner": "Solutions Engineer", "timebox_days": 3, "decides": f"Go or change course on {best['name']}"} for u in best["unknowns"]]
    for r in study["ranked"][1:]:
        if r["verdict"] == "spike":
            spikes.append({"question": f"Can {r['name']} close its gap: {r['reasons'][0]}", "owner": "Architect", "timebox_days": 2,
                           "decides": "Whether the runner-up stays a fallback"})
            break
    tasks = [
        ("Week 1", "Freeze interfaces and tolerance; capture reference vectors", "Architect + customer engineer"),
        (f"Weeks 2-{max(2, poc_weeks // 2)}", f"Run the spikes, then build the thin vertical slice on {best['name']}", "Solutions Engineers"),
        (f"Weeks {max(2, poc_weeks // 2) + 1}-{poc_weeks - 1}", "Harden, measure against every success criterion, record the evidence", "Solutions Engineers"),
        (f"Week {poc_weeks}", "Readout: results, residual risks, statement of work for the next phase", "Architect"),
    ]
    return {
        "discovery": d,
        "study": study,
        "poc": {
            "architecture": best["name"],
            "weeks": poc_weeks,
            "in_scope": [f"One end-to-end chain from {src} to the target hardware", "Measurement harness and evidence pack"],
            "out_of_scope": ["Production hardening", "Integration with the customer's fielded system", "Anything not named in a success criterion"],
            "interfaces": [f"Input: recorded sample vectors in the customer's existing format (from {src})",
                           "Output: result vectors and a metrics report (latency, power, error)",
                           "Control: a single command-line entry point the customer can run themselves"],
            "success_criteria": success,
            "spikes": spikes,
            "tasks": [{"when": a, "what": b, "who": x} for a, b, x in tasks],
            "sow_outline": ["Objective and decision the PoC supports", "Scope, interfaces and exclusions", "Success criteria and how each is measured",
                            "Customer inputs and dates", "Schedule and fixed price for the PoC; options for the next phase"],
        },
    }
