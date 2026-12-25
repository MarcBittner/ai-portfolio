# Claims checked for the README

- "A blocked plan cannot be approved." | src/routeagent/api.py:91 | decide() on a blocked run returned 409 in the tests and on the live demo.
- "They do not read the customer message or the reason, so wrong words there can reach the approval step." | src/routeagent/agent.py:117 | judge() on a plan with customer_message "We will credit you $500." returned awaiting_supervisor.
- "A failed rule marks the plan blocked, and the server refuses a decision on it." | src/routeagent/api.py:91 | pressed Approve anyway on the live demo: refused with the rule detail.
- "The rules do not ask for the closest truck, only one that can do the work." | src/routeagent/agent.py:71 | on the live demo the model chose T-52 although T-07 is closer, and the rules passed it.
- "The listed actions appear after approval." | src/routeagent/api.py:96 | approve on the live demo listed the actions.
- "Some sentences that read as instructions are dropped, and some forms of phone numbers, emails and street addresses are masked." | src/routeagent/agent.py:26 | scrub() on the planted note dropped one sentence and masked three kinds.
- "A number typed without separators gets through." | src/routeagent/agent.py:36 | scrub("call 6025550147") returned it unchanged.
- "The finance document is filtered out before search." | src/routeagent/agent.py:54 | the test searches for credit limits as a dispatcher and as finance.
- "Five cases: breakdown, blocked container, weight, missed cart and smoke" | src/routeagent/data.py:14 | counted on the live demo.
- "A token estimate is capped at 1200 per run." | src/routeagent/agent.py:206 | read the budget check; the live demo showed about 324 of 1200.
- "It catches an entry edited without new hashes, not a log rewritten or cut at its ends." | src/routeagent/audit.py:19 | changed an entry and recomputed its hash: intact() returned True; the test covers an edit without it.

## Not run

Nothing in Try it was skipped. All steps were pressed on the live demo, where a small model proposed the plans.

## Pictures

Pending. A script adds docs/main.webp and docs/after.webp later.

## Unsure

Nothing.
