# Claims: agent-token-spend-chargeback-mcp

Run on a local copy: `./run.sh setup`, `./run.sh test` (12 tests passed), `./run.sh serve`, and a Chromium walk of the page.

- "The requester is refused as approver." | src/tokenledger/service.py:105 | Pressed "Finance approves own request": denied by maker-checker. Also with a $4,000 request by the finance token: same refusal
- "Above $2,500, one approval leaves the budget unchanged." | src/tokenledger/service.py:92 | $4,000 request: budget $6,500 after Finance, $10,500 after Procurement. 2,500 needs finance; 2,500.01 needs both. Three requests of 2,500 each need finance only
- "A read-only agent does not get the approval tool." | src/tokenledger/mcp.py:57 | `tools/list` with the agent token returned three read tools; "Agent tries to approve" was denied by scope
- "This holds per token: it cannot tell that two tokens belong to one person." | src/tokenledger/service.py:105 | Read: only the name on the token is compared
- "Changing a logged entry breaks the chain." | src/tokenledger/audit.py:23 | Pressed "Tamper with entry": "BROKEN at entry 4". Removing a middle entry was reported; removing the last one was not, so the README says so
- "A reason with an email address or a card number is refused." | src/tokenledger/service.py:88 | Pressed the card number button: denied by pii-filter. "4111.1111.1111.1111" and a personal name passed the filter, so the README says so
- "In the budgets table, risk-fraud has spent about half its $6,500 budget, yet its state is `at-risk`: the projected month end is $8,304." | src/tokenledger/ledger.py:40 | Page showed spent $3,376, used 51.9%, projected $8,304, state at-risk
- "Press **Procurement approves**: the budget rises to $10,500." | src/tokenledger/service.py:115 | Page showed $10,500 after the second approval

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- An outside MCP client: only the page and `curl` were used against `/mcp`.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
