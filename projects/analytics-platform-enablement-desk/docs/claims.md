# Claims in the README and what was run

The app was run locally from this folder with uvicorn and driven with Chromium.

- "It is refused, because the access matrix does not list that role for the team." | src/enablement/core.py:56 | Grant on REQ-104: "The access matrix does not allow ACCOUNTADMIN for Player CRM."
- "The SQL statement appears in the Change log." | src/enablement/core.py:190 | without an approver: refused; with Compliance officer: GRANT ROLE RISK_PII_READ TO USER "TOM";
- "It asks the Data Science lead why credits went from 610 to 1490, and lists idle seats to give back before renewal." | src/enablement/core.py:105 | read the note: 610 to 1490 (+144%), three tools with idle seats
- "Press Restart job on INC-503: the runbook says a restart will not fix it." | src/enablement/core.py:134 | "RB-03 says a restart will not fix this. Escalate to Engineering."
- "Press it on INC-501, and the job is marked as restarted." | src/enablement/core.py:136 | "Followed RB-01. Job restarted."
- "The access matrix decides, not the button." | src/enablement/core.py:59 | test_matrix_allows_blocks_and_asks_for_the_named_approver; picked the approver without signing in
- "Old access is looked for as well." | src/enablement/queries.sql:9 | three grants listed, two outside the matrix and one unused for more than 90 days; Remove access logged a REVOKE statement
- "Cost without an owner stays visible." | src/enablement/queries.sql:19 | the table shows Unattributed with 515 of 5120 credits; test_cost_attribution_adds_up_and_flags
- "A runbook decides whether a restart is safe." | src/enablement/core.py:133 | INC-504: refused without a runbook, then drafted RB-04 and refused again; coverage stayed at 75%
- "Statements are written, not run." | src/enablement/core.py:42 | the only connection opened is the DuckDB database in memory
- "Known gap: the note on a declined request says that the role is not listed, even when it is." | src/enablement/core.py:68 | declined REQ-101, which the matrix allows: the note says the role is not listed

pytest: 5 passed.

## Not run

- The live address and the badge addresses: this network refuses them. The Try it steps were done on a local run instead.

## Pictures

Pending. Suggested: main.webp is Access requests after a reset; after.webp is Overnight failures after step 4.

## Unsure

None.
