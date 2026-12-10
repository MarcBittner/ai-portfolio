"""Labelled cases: what the scan must find in each repository, and which patch must be blocked."""
from __future__ import annotations

import json
import sys

from . import pin, scan
from .companies import COMPANIES

GAPS = {
    "kennel": {"secrets", "deploy", "tests", "ci", "staging", "flags", "agents"},
    "dentallab": {"secrets", "deploy", "tests", "ci", "staging", "flags", "agents"},
    "marina": {"secrets", "deploy", "tests", "ci", "staging", "flags", "agents"},
}
FIXED_FILES = {
    "bin/deploy": "#!/bin/sh\nkamal deploy",
    ".github/workflows/ci.yml": "steps:\n  - run: bundle exec rspec",
    "config/environments/staging.rb": "Rails.application.configure do end",
    "config/initializers/feature_flags.rb": "Flipper.enable(:first_waiver)",
    "spec/models/invoice_spec.rb": "describe Invoice do end",
    "config/database.yml": "production:\n  password: <%= ENV['DB_PASSWORD'] %>",
    "CLAUDE.md": "Run the specs before opening a change.",
}


def run() -> dict:
    rows = []
    for key, company in COMPANIES.items():
        found = {g["id"] for g in scan.scan(company["files"], company["next_module"])}
        rows.append({"case": f"{company['name']}: scan finds the known gaps", "ok": found == GAPS[key]})
        for patch, want in (("a", "ship"), ("b", "blocked"), ("c", "blocked")):
            got = pin.review(key, patch)["verdict"]
            rows.append({"case": f"{company['name']}: patch {patch.upper()} is {want}", "ok": got == want})
        noop = pin.check(key, pin.RULES[key].today)["verdict"]
        rows.append({"case": f"{company['name']}: a patch that changes nothing is blocked", "ok": noop == "blocked"})
    repaired = {**COMPANIES["kennel"]["files"], **FIXED_FILES}
    rows.append({"case": "Control: a repaired repository has no gaps",
                 "ok": scan.scan(repaired, "app/models/invoice.rb") == []})
    return {"passed": sum(r["ok"] for r in rows), "total": len(rows), "cases": rows}


if __name__ == "__main__":
    report = run()
    print(json.dumps(report, indent=2))
    sys.exit(0 if report["passed"] == report["total"] else 1)
