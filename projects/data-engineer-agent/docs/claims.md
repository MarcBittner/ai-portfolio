# Claims

Runs were made on a local copy with the commands under Run it, once with a gateway address that does not answer and once with a stand-in gateway whose reply was typed by hand. A Chromium browser did the page steps.

- "**Code finds the fault, not the model.**" | src/observe.ts:14, src/observe.ts:43 | With no model answering, "Customer emails went blank" gave 33% null in raw_customers and five downstream names, and "Nothing is wrong" gave none.
- "**A model plan has to keep the checks.**" | src/agent.ts:87 | Stand-in plans: the three steps in another order were accepted; a plan without detect_orders was replaced by the rule plan. Attempt to break it: a summary with an invented number was shown as written, which is the stated limit.
- "**Drafted SQL passes a guard and a dry run.**" | src/guard.ts:7, src/agent.ts:142 | Stand-in drafts: an email column, a table out of scope, a nested star and a query with no rows were refused, and the template was shown. Attempts to break it: a query with specially quoted column names returned the email column and was accepted, and so was "SELECT 1". Both are in the stated limit.
- "The page reports 33% blank emails in `raw_customers` and names five things downstream." | src/warehouse.ts:83, src/observe.ts:43 | Page run: 33% null; dim_customers, fct_revenue_daily, churn_model_features, crm_health_sync, exec_revenue_dashboard.
- "The page says "25 of 25 cases pass"." | src/evals.ts:1, web/main.tsx:251 | Page run and `npm run eval`: 25/25 passed.
- "**Tests:** six tests cover the plan check, model failure, the resume gate, the SQL scope, the templates and the approval flow over HTTP." | test/agent.test.ts:12, test/agent.test.ts:64 | `npm test`: 6 tests, 6 pass.
- "**Detection:** flags a row count more than 30% away from the median, a changed column list, or a share of blanks more than 5 points above the median." | src/observe.ts:22, src/observe.ts:24, src/observe.ts:36 | The code compares with 0.3 and 0.05. The eval suite found all three faults and reported none for the healthy night.
- "The server holds 40 sessions and drops the oldest." | src/app.ts:12, src/app.ts:38 | After 40 newer sessions, the first one answered "run not found".
- "**A resume is refused while a check fails.**" | src/agent.ts:168, src/actions.ts:16 | Resume as admin on the shrunken load, the renamed column (two checks failing at once) and the blank emails: 403 each time, and accepted after the repair. Refused by role as `operator` and as `Admin` with a capital.
- "The limit: the sync starts open, and bad data does not pause it." | src/warehouse.ts:78, src/actions.ts:31, src/actions.ts:47 | Blank emails incident: `paused` was 0 at the start, 0 after the pause was rejected and 0 after the refused resume. Only the approved pause sets it to 1.
- "M -->|summary, unchecked| P" | src/agent.ts:119 | Read `narrate`: the reply is stored as the summary with no check. The plan is checked at src/agent.ts:87 and the SQL draft at src/agent.ts:138.

## Not run

- The live address: the network here refuses it. The five Try it steps were done on the local copy instead, and each gave the result described.
- A real model: none was available, only the stand-in gateway.

## Pictures

Pending: `main.webp` and `after.webp`. The old `docs/screenshot.png` is no longer linked.

## Unsure

None.
