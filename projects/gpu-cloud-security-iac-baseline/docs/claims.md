# Claims

Line numbers are in this project's files. "App" means the live address driven with a browser script; "local" means the code called through FastAPI's TestClient or Python.

- "Code decides and the model rewords." | src/secbase/api.py:128 | local: analyze, decide and pipeline runs with no gateway set gave the same findings and outcomes as the app; only /api/narrate calls the gateway.
- "Plain functions produce the findings, fix options, gate results and ranking." | src/secbase/remediate.py:139 | pytest -q, 24 passed
- "Its reply is dropped if it contains a run of digits that the facts lack, runs over 600 characters, or uses "was" or "were"." | src/secbase/llm.py:34 | local: grounded("20 hosts were touched","20") was False
- "The limit: meaning and spelled-out numbers are not checked, so "Fifty hosts" passes where the facts say 20." | src/secbase/llm.py:31 | second reader: stubbed reply "Fifty hosts are disrupted." was shown
- "A fix is tested before it is recommended." | src/secbase/remediate.py:119 | app: opened three findings, each option showed cleared or not cleared
- "The recommended one passes the gate, clears the finding and adds no new finding." | src/secbase/remediate.py:142 | app: the add-deny-rule option was not cleared and not recommended
- "The limit: a fix that passes the gate but leaves the finding in place can still be approved." | src/secbase/actions.py:42 | local: approved add-deny-rule, status 200, finding not cleared
- "The server refuses a blocked fix." | src/secbase/actions.py:42 | local: POST approve drop-all-bmc-rules and compliance-lock gave 422
- "A fix is blocked if its host figure is over 50, its tenant figure is over 1, or it is marked as not reversible." | src/secbase/remediate.py:97 | app: refusals shown for 160 hosts and 2 tenants; local: compliance-lock refused as not reversible
- "The limit: tenant figures and reversibility are typed into each option, so the added deny rule counts no tenant, and the staged patch fix counts only its first wave of 20 hosts." | src/secbase/remediate.py:61 | app: add-deny-rule passed the gate; staged-waves showed 20 hosts
- "An approval needs a typed name." | src/secbase/actions.py:45 | local: approver " x " gave 422, ".." was accepted; app: empty name refused
- "It must have two characters after spaces are trimmed, and each decision is linked to the one before by a hash." | src/secbase/actions.py:52 | app: audit row showed the hash after the previous one
- "Some faults show only after apply." | src/secbase/pipeline.py:23 | app: third run passed policy tests and failed verify
- "You see five findings, each marked as a hand edit or a module defect, and a drift report listing four changes." | src/secbase/service.py:33 | app: pressed Analyze, saw 5 findings and 4 drift rows
- "Three fixes appear." | src/secbase/remediate.py:48 | app: pressed Open on the first row
- "Three scripted runs for a second campus: one completes, one stops, one rolls back" | src/secbase/pipeline.py:12 | app: pressed all three
- "Then type at least two characters in the approver name box and press Approve on the recommended fix." | src/secbase/actions.py:46 | app: typed a name, approved, 4 findings left
- "Data: site.py generates the campus, then adds four hand edits." | src/secbase/site.py:74 | app drift report listed 4
- "Rules: seven, from network exposure to patch age and missing alerts." | src/secbase/rules.py:119 | app header line said 7 rules

## Not run

- Nothing in Try it was skipped; steps 1 to 4 were done on the live address, step 5 opened both tabs.
- Explain with model was tried once on the live address through the API, not by pressing the button.
- The Run it block was run in a copy of the folder.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
