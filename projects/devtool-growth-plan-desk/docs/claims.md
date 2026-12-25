# Claims

- "The model does not judge the channels." | src/growth_plan/api.py:18 | served without a gateway: table, plan and slider all worked
- "An off-topic summary is hidden." | src/growth_plan/llm.py:15 | test_summary_off_topic_discarded passed; on_topic returned True for a reply with an invented figure
- "The page names the model tier." | src/growth_plan/static/index.html:59 | live page showed tier fallback; local page showed tier offline
- "Gains are discounted." | src/growth_plan/analysis.py:7 | slider at 50 showed 11.6 gained and 4 lost
- "The integration marketplace costs $95 an account, paid search $7,380, and paid social has won none." | src/growth_plan/data.py:12 | .venv/bin/growth-plan printed cac=95, cac=7380 and won=0

## Not run

- Dockerfile: not built.
- Local run with a model gateway: none available. The live address answered with a model.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
