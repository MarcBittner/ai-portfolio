# Claims

- "Three findings appear: 2 units where the test allows 1, no authorization on file, and $5,800 set to go out with nobody looking." | src/lcvd/domain.py:79 | live page: blocking findings 3
- "Code decides which change can be approved." | src/lcvd/api.py:86 | live page: Approve on a blocked change answered with the reasons
- "A change that raises units or the amount is blocked." | src/lcvd/domain.py:135 | live page: 9 units and $9,000 blocked; pytest passed; EVAL_GUARD 8/8
- "So is one that turns on automatic submission, removes specialist review, or sets a billed amount to $0 on a line that is not a duplicate." | src/lcvd/domain.py:135 | python -m lcvd.evaluate: guard 8/8
- "The limit: lowering is allowed, so an amount of $1 passes." | src/lcvd/domain.py:135 | judged units 1, billed 1 on the first case: passed
- "A line over $300 set to submit without a person is flagged." | src/lcvd/domain.py:13 | first case: flagged at $5,800
- "A line that still bills something, with fewer than 7 days left, needs the specialist review flag." | src/lcvd/domain.py:99 | third case: flagged, 4 days left
- "The limit: such a line can carry the flag and still be set to submit automatically." | src/lcvd/domain.py:79 | third case with review 1 and auto 1: passed, route submits automatically
- "It answers when no gateway is configured, and when the gateway refuses the connection." | src/lcvd/kit.py:84 | pytest unreachable case passed; local run without a gateway
- "The limit: a mistyped gateway address or a reply in an unexpected shape can fail the request." | src/lcvd/kit.py:17 | stubbed replies {"choices":null} raised TypeError and [] raised AttributeError
- "Audit log: keeps up to 50 approvals and shows the last 5 entries." | src/lcvd/api.py:96 | read approve()

## Not run

- The Dockerfile was not built. Run it was done with Python 3.13, not 3.11.
- uvicorn with a gateway set was not run locally; the live demo's model answered step 2.

## Pictures

- Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

- None.
