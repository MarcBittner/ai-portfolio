# Claims: agent-token-spend-chargeback-mcp

Run on a local copy: `./run.sh setup`, `./run.sh test` (12 tests passed), `./run.sh serve`, and a Chromium walk of the page.

- "The requester is refused as approver." | src/tokenledger/service.py:105 | Pressed "Finance approves own request": denied by maker-checker. Also with a $4,000 request by the finance token: same refusal
- "Above $2,500, one approval leaves the budget unchanged." | src/tokenledger/service.py:92 | $4,000 request: budget $6,500 after Finance, $10,500 after Procurement. 2,500 needs finance; 2,500.01 needs both. Three requests of 2,500 each need finance only
- "A read-only agent does not get the approval tool." | src/tokenledger/mcp.py:57 | `tools/list` with the agent token returned three read tools; "Agent tries to approve" was denied by scope
- "This holds per token: it cannot tell that two tokens belong to one person." | src/tokenledger/service.py:105 | Read: only the name on the token is compared
- "Changing a logged entry breaks the chain." | src/tokenledger/audit.py:23 | Pressed "Tamper with entry": "BROKEN at entry 4". Removing a middle entry was reported; removing the last one was not, so the README says so
- "In the budgets table, risk-fraud has spent about half its $6,500 budget, yet its state is `at-risk`: the projected month end is $8,304." | src/tokenledger/ledger.py:40 | Page showed spent $3,376, used 51.9%, projected $8,304, state at-risk
- "Press **Procurement approves**: the budget rises to $10,500." | src/tokenledger/service.py:115 | Page showed $10,500 after the second approval
- "The last MCP call the page made, with its response. After an approval this is the budget refresh" | src/tokenledger/static/index.html:44 | Clicked every button except the reset in Chromium: both approvals and "Agent tries to approve" left a `get_budget_status` call in the box; "Show log + verify chain" and "Tamper with entry" left the box as it was
- "A plain email address or card number in the reason is refused." | src/tokenledger/service.py:88 | Refused: "a@example.com", "A.B@EXAMPLE.COM", "4111 1111 1111 1111", the same number twice with "and" between, and an address next to a card number the filter misses
- "A card number means 13 to 19 digits that pass the Luhn check, in one run or split by single spaces or dashes." | src/tokenledger/service.py:16 | Caught: 4111111111111111, 4111-1111-1111-1111, 4111 1111 1111 1111 and a 15 digit number. Read: the pattern takes 13 to 19 digits
- "Names, an email address with a space in it, and a card number with dots, double spaces or more digits beside it can get through." | src/tokenledger/service.py:16 | Passed: "Jane Doe", "a @example.com", "4111.1111.1111.1111", the number with double spaces, "4111 1111 1111 1111 123", "4111 1111 1111 1111 12/27" and "order 77 4111 1111 1111 1111"
- "tool calls refused by a permission check or the filter are logged." | src/tokenledger/service.py:47 | One new entry each: no token, scope, wrong team, role, own request, and an email address in the reason
- "A refused `tools/list` is not, nor is a call with an unknown tool, team or request, an amount out of range, or an already approved request." | src/tokenledger/mcp.py:54 | No new entry: `tools/list` with no token and with the token "bad", tool "nope", team "nope", amount 0, request "BR-9", and a second approval of an approved request

## Not run

- The live address: this network refuses it. The Try it steps were done on a local copy.
- An outside MCP client: only the page and `curl` were used against `/mcp`.

## Pictures

Pending. `docs/main.webp` and `docs/after.webp` are linked and are taken later by a script.

## Unsure

Nothing left. Sentences that could not be shown were deleted.
