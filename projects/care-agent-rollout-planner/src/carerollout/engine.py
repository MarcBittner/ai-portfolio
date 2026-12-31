"""Which processes an agent may take on, what each is worth, and whether the trial holds up. No model is called."""

SMALL_HOURS = 20
WAVES = {
    "now": "Start now",
    "next": "Second wave",
    "blocked": "Blocked",
    "skip": "Not worth building",
}


def assess(process: dict, systems: dict, rate: float) -> dict:
    used = [systems[s] for s in process["systems"]]
    hours = process["cases"] * process["share"] * (process["minutes"] - process["review_minutes"]) / 60
    hours = round(max(hours, 0.0), 1)
    no_baa = [s["name"] for s in used if s["phi"] and not s["baa"]]
    no_api = [s["name"] for s in used if not s["api"]]
    reasons, needs = [], []
    if no_baa:
        wave = "blocked"
        reasons.append(f"Patient data in {', '.join(no_baa)} and no business associate agreement signed for it.")
        needs.append(f"Sign the agreement for {', '.join(no_baa)}, or keep patient data out of it.")
    elif hours < SMALL_HOURS:
        wave = "skip"
        reasons.append(f"Saves under {SMALL_HOURS} hours a month once checking time is taken off.")
    elif no_api:
        wave = "next"
        reasons.append(f"{', '.join(no_api)} has no API, so a connector has to come first.")
        needs.append(f"Build or buy a connector for {', '.join(no_api)}.")
    elif process["writes"] and process["review_minutes"] <= 0:
        wave = "next"
        reasons.append("It changes records and nobody checks it.")
        needs.append("Name who checks each change and how long it takes.")
    else:
        wave = "now"
        reasons.append("Every system has an API and the agreements it needs.")
    if process["writes"]:
        needs.append("A person approves each change to a record.")
    if any(s["phi"] for s in used):
        needs.append("Log who and what read patient data; give the agent only the fields it needs.")
    return {**process, "hours": hours, "value": round(hours * rate), "wave": wave, "wave_name": WAVES[wave],
            "reasons": reasons, "needs": needs}


def plan(processes: list[dict], systems: list[dict], rate: float, fee: float) -> dict:
    by_id = {s["id"]: s for s in systems}
    order = list(WAVES)
    rows = sorted((assess(p, by_id, rate) for p in processes), key=lambda r: (order.index(r["wave"]), -r["hours"]))
    totals = {w: round(sum(r["hours"] for r in rows if r["wave"] == w), 1) for w in order}
    monthly = sum(r["value"] for r in rows if r["wave"] == "now")
    payback = round(fee / monthly, 1) if monthly else None
    return {"rows": rows, "hours": totals, "monthly_value": monthly, "payback_months": payback,
            "proposal": proposal(rows, totals, rate, fee, monthly, payback)}


def proposal(rows: list[dict], totals: dict, rate: float, fee: float, monthly: int, payback: float | None) -> str:
    def names(wave: str) -> list[str]:
        return [f"  - {r['name']} ({r['team']}): {r['hours']} hours a month" for r in rows if r["wave"] == wave]

    lines = ["Proposal: AI agents for Alder Fork Clinics (made up)", "",
             "Measure we agree on: staff hours saved each month, after the time spent checking the agent.", "",
             f"Phase 1, start now: {totals['now']} hours a month, worth ${monthly:,} at ${rate:,.0f} an hour."]
    lines += names("now") or ["  - nothing is ready yet"]
    lines += ["", f"Phase 2, after connectors and checks: {totals['next']} hours a month."]
    lines += names("next") or ["  - none"]
    blocked = [r for r in rows if r["wave"] == "blocked"]
    if blocked:
        lines += ["", "Not before this is settled:"]
        lines += [f"  - {r['name']}: {r['reasons'][0]}" for r in blocked]
    back = f"paid back in {payback} months by phase 1" if payback is not None else "no payback until phase 1 has work"
    lines += ["", f"Fee for phase 1: ${fee:,.0f}, {back}.",
              "We widen a process only after a sample of its answers meets the agreed accuracy."]
    return "\n".join(lines)


def check(sample: list[dict], target: float, hours: float) -> dict:
    wrong = [c for c in sample if c["agent"].strip().lower() != c["record"].strip().lower()]
    accuracy = round(100 * (len(sample) - len(wrong)) / len(sample), 1)
    # Told "active" when the record disagrees: the patient finds out at the desk or on the bill.
    harmful = [c["case"] for c in wrong if c["agent"].strip().lower() == "active"]
    if accuracy >= target and not harmful:
        verdict, why = "widen", "It meets the agreed accuracy and no patient was wrongly told they are covered."
    elif accuracy >= target:
        verdict, why = "hold", (f"Accuracy meets the target, but {len(harmful)} cases were wrongly marked covered. "
                                "Send every 'active' answer to a person until that is fixed.")
    else:
        verdict, why = "stop", f"Accuracy {accuracy}% is under the agreed {target:g}%. Do not report hours for it yet."
    return {"accuracy": accuracy, "wrong": [c["case"] for c in wrong], "harmful": harmful, "verdict": verdict,
            "why": why, "hours_to_report": hours if verdict == "widen" else 0.0}
