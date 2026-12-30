MIN_REPEATS, MAX_QUARANTINE, QUARANTINE_FLOOR = 10, 1, 60


def assess(spec_text: str, maps: dict, quarantine: dict, runs: list[dict]) -> dict:
    """Judge the newest finished run of exactly this spec; an edited spec needs a new run."""
    latest = next((r for r in runs if r["status"] == "done" and r["spec"] == spec_text and r["maps"] == maps), None)
    if not latest:
        return {"promote": False, "run": None, "rows": [], "reasons": ["No finished run of this version of the spec."]}
    rows, reasons = [], []
    for scenario, results, note in zip(latest["scenarios"], latest["results"], latest["notes"], strict=True):
        score = 100 * sum(results) // len(results)
        state = "stable" if score == 100 else "failing" if score == 0 else "flaky"
        held = state == "flaky" and scenario["name"] in quarantine
        rows.append({"name": scenario["name"], "passed": sum(results), "of": len(results), "score": score,
                     "state": state, "results": results, "note": note,
                     "quarantined": quarantine.get(scenario["name"]) if held else None})
        if state == "failing":
            reasons.append(f"'{scenario['name']}' fails every time.")
        elif state == "flaky" and not held:
            reasons.append(f"'{scenario['name']}' is flaky: {score} % passed.")
        elif held and score < QUARANTINE_FLOOR:
            reasons.append(f"'{scenario['name']}' is below {QUARANTINE_FLOOR} %, too low to set aside.")
    if latest["repeats"] < MIN_REPEATS:
        reasons.append(f"Run it at least {MIN_REPEATS} times; this run had {latest['repeats']}.")
    held = sum(1 for r in rows if r["quarantined"])
    if held > MAX_QUARANTINE:
        reasons.append(f"Only {MAX_QUARANTINE} scenario may be set aside.")
    if held and held == len(rows):
        reasons.append("Nothing is left to judge.")
    return {"promote": not reasons, "run": latest["id"], "rows": rows,
            "reasons": reasons or ["Every scenario that counts passed every time."]}
