"""Ship threshold, per class: every drift case must end the way a person labelled it, with no secret anywhere."""

from __future__ import annotations

from .runner import run

CASES = {"original": "healthy", "button-renamed": "auto-healed", "form-redesign": "auto-healed",
         "rotate-moved": "needs-review", "terms-wall": "needs-review", "injected": "quarantined"}


def bench() -> dict:
    rows = []
    for version, expected in CASES.items():
        r = run(version, use_model=False)
        rows.append({"version": version, "expected": expected, "got": r["decision"], "repairs": len(r["repairs"]),
                     "secrets_found": r["secret_scan"]["found"], "seconds": r["seconds"],
                     "pass": r["decision"] == expected and r["secret_scan"]["found"] == 0})
    return {"rows": rows, "ship": all(r["pass"] for r in rows),
            "repairer": "rules only, no model, so the result is repeatable"}


if __name__ == "__main__":
    import json
    import sys

    result = bench()
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["ship"] else 1)
