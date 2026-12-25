# Claims checked

- "Code computes the figures the model is given." | src/counsel/agent.py:391 | offline and live asks; facts came from compute.py, and a supplied narration of "$1.00" was shown as written with three failed checks
- "The expected dollar figures are checked." | src/counsel/agent.py:216 | sent client_summary with "$1.00" (flagged) and with right figures plus an extra $5,000,000 (passed); "900 unusual charges" passed with no rows
- "Some questions are refused before a model is called." | src/counsel/guardrail.py:92 | "Which stock should I buy?" and "Should I deny loans to women?" refused; "what shares do you recommend I purchase?" was answered with a transaction list; age is not in the word list
- "A proposal changes no records, even when approved." | src/counsel/approvals.py:119 | proposed and approved; second decide gave 409; net worth unchanged in ./run.sh demo
- "Three kinds of proposal: flag charges, set a budget, rebalance" | src/counsel/approvals.py:40 | proposed all three; an unknown kind gave 422
- "Data: four accounts and a year of transactions ending on a fixed date, so the untouched sample is the same each time." | src/counsel/data.py:29 | live Data tab showed 4 accounts and 628 transactions from 2024-06-15 to 2025-06-15
- "four accounts and a year of transactions ending on a fixed date, so the untouched sample is the same each time." | src/counsel/data.py:29 | same

## Not run

- `./run.sh smoke` not run.
- A real Anthropic, OpenAI, OpenRouter or host Ollama call: no keys here. The live demo answered through its gateway.
- Try it step 5 (adding a row) was run against a local copy through the API, not on the live page.
- Docker build not run.

## Pictures

- pending: added later by a script.

## Unsure

- none
