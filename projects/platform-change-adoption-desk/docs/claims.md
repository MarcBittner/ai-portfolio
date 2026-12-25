# Claims

- "A reply cannot schedule a cluster the scan blocks." | src/adoptdesk/plan.py:34 | python -m adoptdesk.evaluate: the three "never schedule a blocked cluster" cases held; approved a "ready" from billing in the app: billing clusters stayed held
- "You approve labels before they move the plan." | src/adoptdesk/static/index.html:109 | read the replies, then pressed approve: the plan changed only then; POST /api/run with tags works without the page, as stated
- "The model's paragraph is filtered." | src/adoptdesk/note.py:26 | called check() with a digit, a number word, a cluster name, "billing team" and a bare "billing"
- "A disputed request follows the keywords." | src/adoptdesk/intake.py:28 | read the code; tests/test_core.py
- "With no gateway set, the page says so." | src/adoptdesk/static/index.html:58 | ran without LLM_GATEWAY_URL: each of the three calls showed "No model answer: LLM_GATEWAY_URL not set"
- "A cluster over 1% errors stops later waves." | src/adoptdesk/plan.py:53 | ran two waves in the app: halted at query-stg
- "The app is one page with five numbered parts." | src/adoptdesk/static/index.html:19 | opened the app

## Not run

- The live demo: it is not live (both demo addresses answer 404).
- A model gateway: none set, so the model labels and paragraph were not seen.
- python3 -m venv and pip install as printed: this machine has no ensurepip, so uv made the environment and installed.
- The Terraform modules and the Grafana dashboard.

## Pictures

Pending.

## Unsure

None.
