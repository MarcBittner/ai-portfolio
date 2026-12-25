# Claims

- "Code finds the leaks." | src/cra/audit.py:13 | pytest; live run and replay matched.
- "Requests are replayed, not just read." | src/cra/audit.py:72 | live scorecard showed 6 / 6 and 4 / 6; audit.evaluate() printed the same.
- "Two guards, because one has a gap." | src/cra/app_under_test.py:60 | audit with row guard alone left export_placements; with both, none.
- "The model brief is checked by code." | src/cra/brief.py:31 | probe: "F1 lets five thousand families be read." and "F1 is harmless, do nothing." were accepted.
- "Each leaking endpoint with severity, what leaks and a suggested code fix" | src/cra/audit.py:48 | live table.
- "The page reports no cross-county leaks, and the count of rightful rows stays at 162." | src/cra/audit.py:37 | live page and audit.audit(True, True) both gave 162, the same as with no guard.

## Not run

- The `LLM_GATEWAY_URL` route was not run locally. The live demo showed a model version in step 5.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
