# README claims

- "Code does the money arithmetic." | src/spend/engine.py:66 | read budget_status, detect and savings_summary
- "The limit: the forecast has no seasonality." | src/spend/engine.py:72 | read the forecast lines
- "Dollar figures from the model are checked." | src/spend/ai.py:31 | test_model_explanation_with_invented_figure_is_replaced passed
- "A proposed tool call is checked." | src/spend/ai.py:47 | test_bad_model_tool_call_is_rejected_and_replaced passed
- "The limit: the reason text that comes with it is not checked." | src/spend/ai.py:80 | read propose(): reason is cut to 200 characters only
- "A proposed action waits for Approve." | src/spend/api.py:125 | test_agent_proposal_requires_approval_then_accepts_saving passed
- "The limit: there is no password, so anyone can sign in as either role, and approving a tighter alert changes no alert limit." | src/spend/api.py:63 | asked for both roles with no credential; read decide()
- "The page records 85 percent of the estimate as the realized saving." | src/spend/static/index.html:61 | marked R1 verified: $8,330 of $9,800



- "The limit: the check allows small differences, and percentages and claims in words pass." | src/spend/ai.py:39 | read _known and the dollar pattern
- "65 days of generated rows from a fixed seed." | src/spend/data.py:8 | counted the days from START to END

## Not run

- The live demo: the address answered 404 on 2026-12-25, so Try it was walked on a local copy.
- A real model call: stand-in replies in the tests only.
- `docker build`.

## Pictures

Pending. Not taken in this batch.

## Unsure

- The live address: no record of it was found in the repository beyond the naming pattern.
