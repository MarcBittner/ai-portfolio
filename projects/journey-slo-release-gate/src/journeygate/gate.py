"""The release gate. The pipeline job and the screen call the same function."""


def evaluate(candidate: dict, baseline: dict, budget_remaining: float,
             rules: dict) -> dict:
    ratio_delta = candidate["error_percent"] - baseline["error_percent"]
    p95_delta = 100 * (candidate["p95_ms"] / baseline["p95_ms"] - 1)
    checks = [
        {
            "name": "Synthetic journey passes",
            "ok": candidate["synthetic_passed"] or not rules["synthetic_must_pass"],
            "detail": candidate["synthetic_detail"],
        },
        {
            "name": "Reliability baseline not regressed",
            "ok": ratio_delta <= rules["max_error_ratio_increase"]
            and p95_delta <= rules["max_p95_increase_percent"],
            "detail": (
                f"errors {candidate['error_percent']:.2f}% vs "
                f"{baseline['error_percent']:.2f}%, p95 {candidate['p95_ms']} ms vs "
                f"{baseline['p95_ms']} ms ({p95_delta:+.0f}%, limit "
                f"+{rules['max_p95_increase_percent']}%)"
            ),
        },
        {
            "name": "Rollback has been tried",
            "ok": candidate["rollback_rehearsed"]
            or not rules["rollback_must_be_rehearsed"],
            "detail": "rehearsed in pre-production" if candidate["rollback_rehearsed"]
            else "no rollback rehearsal recorded for this build",
        },
        {
            "name": "Error budget allows a change",
            "ok": budget_remaining >= rules["min_error_budget_remaining_percent"],
            "detail": f"{budget_remaining:.0f}% of the budget left, needs "
            f"{rules['min_error_budget_remaining_percent']}%",
        },
    ]
    return {"passed": all(c["ok"] for c in checks), "checks": checks}
