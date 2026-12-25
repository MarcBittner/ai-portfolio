# Claims and what was run to check them

The Try it steps were run in Chromium on the live address; its page file is identical to `src/mdmdesk/static/index.html`.
The break attempts were run on a local server, ports 8300 to 8302, with Python 3.11.

- "Three suppliers become **Golden**, which means approved." | src/mdmdesk/static/index.html:165 | live: pressed the button, counter read "5 suppliers, 3 approved"
- "Three suppliers come back, with a note that 2 suppliers and $313,000 of spend were left out until approved." | src/mdmdesk/store.py:59 | live: "3 rows returned. Left out until approved: 2 suppliers, $313,000 of spend."
- "Groups nine records from three systems into five suppliers, for a person to approve" | src/mdmdesk/mdm.py:29 | live: "9 source records, 5 suppliers, 0 approved"
- "Calls a tool over MCP as one of three people, and shows the request and response" | src/mdmdesk/data.py:25 | read the three entries; live: called as two of them
- "Three changes, each with Terraform text, a test run, an approver and a release button" | src/mdmdesk/policy.py:28 | read the three changes; live: ran tests and released or was refused on each
- "**A matching tax ID joins records.**" | src/mdmdesk/mdm.py:35 | added a record named "Zebra Quantum Foods" with Northlake's tax ID: joined, 4 records, names 32% alike, no warning
- "**Approve all safe matches** skips them, though their own **Approve** buttons still work." | src/mdmdesk/static/index.html:130 | live: pressed it, the two Summit rows stayed unapproved. Local: approving G4 by itself was accepted (status 200)
- "The two Summit suppliers, with different tax IDs, stay apart with a warning." | src/mdmdesk/mdm.py:31 | live: the two Summit rows are separate and tagged "Look before approving"
- "**The supplier tools read approved suppliers.**" | src/mdmdesk/store.py:59 | MCP client before approvals: 0 rows, 5 suppliers, 1722100 left out; live after approvals: 3 rows
- "**The server checks the group before it runs a tool.**" | src/mdmdesk/store.py:49 | live, Try it step 4 and the Audit trail: bank tool as clinical operations refused and logged. Upper case, extra space and a list as the name: "Unknown tool", not run. A call without an id: status 202, not run. `/api/state` with no token returned ****4410
- "**Test results expire when another change is released.**" | src/mdmdesk/store.py:79 | live: ran CHG-120, released CHG-118, released CHG-120: refused as stale
- "**A trial data change is refused under its author's name.**" | src/mdmdesk/store.py:83 | live: CHG-120 as the author refused. Local: other case, trailing space, "anyone" and empty name refused; the quality assurance name sent by hand was accepted
- "For other changes the server does not check the approver's name." | src/mdmdesk/store.py:83 | released CHG-118 with approver "anyone": status 200
- "The server keeps up to 500 sessions and drops the one unused for longest." | src/mdmdesk/api.py:27 | read; not run with 500 sessions
- "An MCP client can use http://localhost:8080/mcp with the bearer token `demo-clin`, `demo-fin` or `demo-help`." | src/mdmdesk/api.py:129 | tools/list with each token on port 8300; the MCP Python SDK client listed and called tools as finance on port 8302

## Not run

- The `Dockerfile` build.
- Run it was done in a copy of the project folder, on ports 8300 to 8302 in place of 8080. pytest: 8 passed.

## Pictures

Pending: `docs/main.webp` and `docs/after.webp` are added later by a script.

## Unsure

- The 500-session limit is read from the code, not exercised.
