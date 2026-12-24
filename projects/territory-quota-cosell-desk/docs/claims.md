# Claims

App: `uvicorn territorydesk.api:app` on a local port, driven in Chromium. API calls with curl.

- "The plan is the best set that fits, not the biggest deals." | src/territorydesk/rules.py:30, src/territorydesk/rules.py:37 | after the recovery plan and after a slipped deal the plan was rebuilt within 20 meetings; a second, separate search over the combinations gave the same value
- "A deal without enough time left is blocked." | src/territorydesk/rules.py:17 | the account in the Discover stage shows "Needs about 14 weeks, only 11 left" and is outside the plan
- "A late delivery stops the next sale." | src/territorydesk/rules.py:20, src/territorydesk/api.py:53 | blocked before Log recovery plan, Work now after one press; the call on an account without a late go-live answers 409
- "Both languages carry the same figures." | src/territorydesk/rules.py:50, tests/test_desk.py:46 | compared the numbers of the two briefs for the eight accounts: hours, saving, price and payback match
- "A partner without experience in the industry is refused." | src/territorydesk/rules.py:75 | picked the first partner for the insurance deal: refused with the reason
- "The server checks this, and also refuses a planned deal when the partner has no free team." | src/territorydesk/rules.py:78 | moved the planned insurance deal to a partner with two of two teams booked: refused
- "It changes to Work now and the forecast rises to NT$9.24M." | src/territorydesk/rules.py:98 | did the step after a reset: NT$8.18M became NT$9.24M
- "The top row shows Quarterly target and Still uncovered at NT$3.82M." | src/territorydesk/rules.py:99 | read after a reset
- "The plan is rebuilt and Still uncovered becomes NT$3.91M." | src/territorydesk/rules.py:99 | did steps 1 to 5 in order
- "Eight deals with stage, odds and value, marked Work now, Later or Blocked with the reason" | src/territorydesk/data.py:39 | counted the rows: 8
- "Sample quarter: 11 weeks and 20 meetings left, a target of NT$12M, and three partners." | src/territorydesk/data.py:4 | read the values: TARGET is 12_000_000

## Not run

- The Try it steps on the live address: the network here refuses it. They were done on a local copy.
- The container image: not built. Local Python was 3.13, the container uses 3.11.

## Pictures

- `docs/main.webp` and `docs/after.webp`: taken from the live page on 2026-12-24.

## Unsure

Nothing left in the README.
