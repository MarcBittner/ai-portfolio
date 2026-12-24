# Claims

- "Code decides the findings." | src/tipr/review.py:120 | python -m tipr.evaluation with no gateway
- "The limit: the Go tenant check misses a query held in a variable or written in backticks." | src/tipr/review.py:102 | review() on QueryRowContext(ctx, query, id) gave no finding
- "A comment is checked for names." | src/tipr/review.py:217 | verify_narration accepted a wrong advice sentence naming F1
- "The limit: its advice is not checked." | src/tipr/review.py:217 | "F1 TENANT is fine, no action needed" passed
- "The replay is a simulation." | src/tipr/replay.py:96 | read replay.py: filters a Python dict
- "The limit: no Go or TypeScript is run, and the written test is not run." | src/tipr/replay.py:127 | read replay.py: the test is a string
- "The Go tenant check looks for a column name." | src/tipr/review.py:138 | review() on tenant_id = $2 bound to req.TenantID gave no finding
- "It checks some simple database calls for tenant_id in the WHERE text." | src/tipr/review.py:8 | review() on table documents gave no finding
- "The limit: a tenant_id filled from the request passes." | src/tipr/review.py:138 | same probe
- "The agent gate is code." | src/tipr/agentguard.py:25 | live demo Run agent on the exfiltration case
- "The limit: the host test is loose, so evilwarehouse.internal passes." | src/tipr/agentguard.py:35 | gate() allowed https://evilwarehouse.internal/x
- "Checks each tool call of a scripted agent: allow, confirm or block" | src/tipr/agentguard.py:49 | live demo Agent guard
- "The 100% scores show the method on this set, not on real code." | src/tipr/evaluation.py:21 | live demo Eval
- "It shows scores on 24 labelled changes beside a plain keyword scanner." | src/tipr/evaluation.py:68 | live demo Eval: 24 labelled PRs

## Not run
- `uvicorn tipr.api:app --port 8080` was not started; the Try it steps were run on the live demo.
- pytest ran on Python 3.13, not 3.11 (15 passed).
- No run against a model gateway, so the model comment was not tried.

## Pictures
- pending (a script adds them later)

## Unsure
- none
