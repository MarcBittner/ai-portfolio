# Claims

App: `uvicorn engagementdesk.api:app` on a local port, driven in Chromium. API calls with curl.

- "One control counts for several frameworks." | src/engagementdesk/library.py:39, src/engagementdesk/rules.py:30 | recorded one fix (stored data encryption) for the SOC 2 and HIPAA client: both readiness figures went up
- "Limit: two of the 14 controls do not map to all four frameworks, and the mapping is a sample, not audit advice." | src/engagementdesk/library.py:22, src/engagementdesk/library.py:24 | counted in Python: 14 controls; change and restore have three clauses
- "Missing or old proof counts as a gap." | src/engagementdesk/rules.py:13, src/engagementdesk/rules.py:17 | pytest: missing, failed and one day past the limit are gaps, a check at the limit is not; the page shows the three states
- "Limit: Record fix and re-collect marks the check as passed without asking for proof." | src/engagementdesk/api.py:89 | pressed it: the row turned current with no further question
- "Sign-off is refused while a gap is open." | src/engagementdesk/api.py:107 | posted the sign-off directly and through the page with two gaps open: 409 naming both; after both fixes: signed off
- "Limit: once given, a sign-off is not taken back if proof goes out of date later." | src/engagementdesk/api.py:110 | read the code: signed_off is set to true here and cleared only by the reset
- "The forecast is a queue for each analyst." | src/engagementdesk/rules.py:39, tests/test_rules.py:25 | moved the late client to each of the four analysts: 51, 27 and 11 days late with three of them, 5 days spare with the one that has 15 days queued
- "Audit date, forecast date, status and open gaps for six clients, worst first" | src/engagementdesk/api.py:42 | counted the rows: six; late clients on top

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
