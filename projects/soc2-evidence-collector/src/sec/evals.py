"""Regression gate: `python -m sec.evals` exits 1 if any labelled case changes."""
import sys

from sec import controls, intake
from sec.snapshot import baseline

LABELLED = [
    ("records@x.gov.example", "SUBPOENA No. A-2026-1. Subscriber information for user_1.", set()),
    ("a.b@gmail.com", "SUBPOENA No. A-2026-2. Subscriber information for user_2.", {"webmail-sender"}),
    ("a@agency.gov", "SUBPOENA No. A-2026-3. All messages for user_3.", {"content-needs-warrant"}),
    ("a@agency.gov", "SEARCH WARRANT W-2026-4. Messages for user_4.", {"unsigned-warrant"}),
    ("a@agency.gov", "SEARCH WARRANT W-2026-5 signed by Judge Roe. Messages for user_5.", set()),
    ("a@agency.gov", "EMERGENCY: a missing child, risk to life. Location for user_6.", set()),
    ("a@agency.gov", "Emergency, send location for user_7 today.", {"no-imminent-harm"}),
    ("a@agency.gov", "Please send what you have on this person.", {"no-legal-basis", "no-account"}),
    ("a@lookalike-police.co", "COURT ORDER C-2026-9. IP logs for user_9.", {"unknown-domain"}),
]
EXPECTED_BASELINE_FAILS = {"IAM-1", "IAM-2", "IAM-3", "MAIL-1", "MAIL-2", "GIT-1", "GIT-2", "AWS-1", "AWS-2", "AWS-3",
                           "MAC-1", "MAC-2", "MAC-3"}


def run() -> dict:
    rows = []
    for sender, text, want in LABELLED:
        got = {f["code"] for f in intake.flags(text, intake.read(text, sender))}
        rows.append({"case": text, "from": sender, "want": sorted(want), "got": sorted(got), "ok": got == want})

    full = controls.evaluate(baseline())
    fixed = baseline()
    for m in full["matrix"]:
        for r in m["results"]:
            if not r["ok"]:
                controls.remediate(fixed, m["id"], r["resource"])
    clean, empty = controls.evaluate(fixed), controls.evaluate({})
    collector = [
        {"case": "sample company: expected controls fail",
         "ok": {m["id"] for m in full["matrix"] if not m["ok"]} == EXPECTED_BASELINE_FAILS},
        {"case": "after every fix: every control passes", "ok": clean["failing"] == 0},
        {"case": "nothing collected: every control fails, none skipped", "ok": empty["passing"] == 0},
    ]
    return {"intake": rows, "collector": collector, "ok": all(r["ok"] for r in rows + collector)}


if __name__ == "__main__":
    result = run()
    for row in result["intake"] + result["collector"]:
        print("PASS" if row["ok"] else "FAIL", row["case"])
    sys.exit(0 if result["ok"] else 1)
