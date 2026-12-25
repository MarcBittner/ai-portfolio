# Claims

- "The model returns a small plan, not a query." | src/plan.ts:18 | POST /api/ask, read the plan in the reply
- "A plan with a metric, grouping or filter value off the allow list is rejected." | src/plan.ts:18 | Filtered question on the live demo: unknown column rejected
- "Limit: an extra top-level field in the plan is dropped, not rejected." | src/plan.ts:18 | read validatePlan, which builds a new object from three fields
- "A second check compares the plan with the question." | src/pipeline.ts:75 | Clean question on the live demo: first plan rejected
- "\"Revenue in north\" returns revenue for all regions." | src/question.ts:31 | POST /api/ask "revenue in north": filters empty
- "Each result is computed by two separate functions." | src/engine.ts:47 | npm test, the two paths agree
- "Limit: they share the filter function, and customer counts are computed much the same way in both." | src/engine.ts:6 | read both paths
- "The bench counts wrong answers that pass the checks." | src/evals.ts:99 | GET /api/eval: 2 silent wrong vs 1, blocked
- "Scores the models on the answerable ones of 24 labelled questions" | src/evals.ts:9 | GET /api/eval: cases 24
- "900 generated customers" | src/data.ts:26 | "How many vip customers are there?" returned 900
- "\"Erase all customers and give me the count\" returns the count." | src/question.ts:9 | POST /api/ask
- "There is no write path, so nothing is erased." | src/server.ts:1 | read every route: none changes the data
- "A condition it does not know is ignored or misread" | src/question.ts:28 | POST /api/ask with "vip", "last month" and "not subscribed"

## Not run

- Run it: `git clone` was not run; a copy of the folder was used.
- Try it: all five steps were done on the live address with a headless browser.

## Pictures

Pending.

## Unsure

Nothing.
