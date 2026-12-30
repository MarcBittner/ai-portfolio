---
name: check-report-view
description: Use before changing the SQL view behind the client dashboard. Runs the view against the source rows and says publish or hold.
---

1. Write the proposed `SELECT` to `change.sql`.
2. Run `PYTHONPATH=src python3 -m viewgate change.sql`.
3. On `HOLD` (exit 1), fix the SQL from the failing line and run it again. Never edit the checks to make a change pass.
4. Report every line of the output with the diff. A person publishes.
