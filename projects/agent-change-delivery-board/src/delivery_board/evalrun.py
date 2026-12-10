"""Labelled specs, scored per tier. Under-tiering is the failure that matters."""

import sys

from delivery_board import intake

CASES = [
    (1, "Fix a typo in the help panel. Snapshot test updated."),
    (1, "Make the table header sticky; component test added."),
    (1, "Change button colour to match the design system, with a test."),
    (1, "Add a loading spinner to the reports page and a test."),
    (1, "Sort the dropdown alphabetically. Unit test."),
    (2, "Add a webhook retry with backoff, tests included."),
    (2, "New connector for a calendar tool, with tests."),
    (2, "Sync meeting notes from the CRM nightly; tests."),
    (2, "Update the protobuf message for activity events, tests added."),
    (2, "Rewrite the date picker. No tests yet."),
    (3, "Raise the advisory fee rounding to four decimals, tests."),
    (3, "Let a read-only role approve transfers, tests."),
    (3, "Migration to drop a column from the households table, tests."),
    (3, "Add SSN to the client export, with tests."),
    (3, "Give the support agent a new tool: update agent tools so it can edit addresses. Tests."),
    (3, "Move SSO login to a new identity provider, tests."),
    (3, "Show each firm its own margin, computed from what customers are charged. Tests."),
]


def run() -> dict:
    rows = []
    for tier in (1, 2, 3):
        mine = [(t, s) for t, s in CASES if t == tier]
        got = [(s, intake.code_triage(s)["tier"]) for _, s in mine]
        under = [s for s, g in got if g < tier]
        rows.append(
            {
                "tier": tier,
                "n": len(mine),
                "exact": sum(g == tier for _, g in got),
                "too_low": len(under),
                "too_high": sum(g > tier for _, g in got),
                "missed": under,
            }
        )
    # one T3 case is phrased to avoid every keyword: code alone is expected to miss it
    return {"rows": rows, "pass": sum(r["too_low"] for r in rows) <= 1}


if __name__ == "__main__":
    result = run()
    for r in result["rows"]:
        print(f"T{r['tier']}: exact {r['exact']}/{r['n']}, too low {r['too_low']}, too high {r['too_high']}")
    print("gate:", "pass" if result["pass"] else "FAIL")
    sys.exit(0 if result["pass"] else 1)
