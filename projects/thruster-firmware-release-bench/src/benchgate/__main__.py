"""CI entry point: `python -m benchgate [change]` exits 1 when the release gate fails."""

import sys

from .build import Builder
from .pipeline import CHANGES, run_pipeline

change = sys.argv[1] if len(sys.argv) > 1 else "main"
if change not in CHANGES:
    sys.exit(f"unknown change; choose from {', '.join(CHANGES)}")
result = run_pipeline(Builder(), change)
for reason in result["reasons"]:
    print("FAIL", reason)
print("PASS" if result["passed"] else "BLOCKED", result["title"])
sys.exit(0 if result["passed"] else 1)
