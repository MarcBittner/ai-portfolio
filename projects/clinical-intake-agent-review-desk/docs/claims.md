# Claims

## Sentences

- "The model does not choose the tools." | src/intake_desk/agent.py:28 | read run_tools: order is fixed per version
- "With case c01 selected, press **Run agent**. The trace shows a red flag and the proposal is urgent escalate." | src/intake_desk/tools.py:17 | walked on the live page
- "A tool can set a floor under the model." | src/intake_desk/agent.py:90 | stub gateway: self_care on c01 raised to urgent_escalate; on c09 under v2 it was kept
- "The red-flag screen is plain pattern matching." | src/intake_desk/data.py:82 | ran both sentences through red_flag_screen
- "A reply with no level in it is not used." | src/intake_desk/agent.py:53 | stub gateway: banana rejected, null content and empty choices gave 500, 'not urgent_escalate' accepted
- "The gate counts dangerous misses apart from accuracy." | src/intake_desk/evals.py:44 | ran gate for v0, v1, v3; added 3 reviewed cases and ran again
- "Agreement counts approvals." | src/intake_desk/api.py:110 | posted an approval with an invented run_id: accepted
- "**Gate:** it blocks a red-flag under-triage, more under-triage than production, over-triage above the 35% cap, or a drop in accuracy beyond a small margin. The rates are rounded to three decimals first." | src/intake_desk/evals.py:44 | cli gate on v0 and v1 printed these reasons
- "**Shared state:** the last 20 reviews, with messages and notes, can be read by any visitor at `/api/review`. Cases added to the eval set change the scores for everyone until a restart." | src/intake_desk/api.py:123 | GET /api/review returned a posted message; added cases changed the scores
- "`python -m intake_desk.cli gate v1-guideline-only` exits with 1 because that version is" | src/intake_desk/cli.py:25 | ran it: exit 1
- "The request sends no key and no model name." | src/intake_desk/llm.py:32 | captured the request on a stub gateway: no authorization header, no model field
- "| `v3-flags-and-meds` | 92% | 1 | 4% |" | src/intake_desk/evals.py:17 | python -m intake_desk.cli eval, and the live table
- "| `v0-escalate-all` | 33% | 0 | 67% |" | src/intake_desk/evals.py:17 | python -m intake_desk.cli eval, and the live table
- "| `v1-guideline-only` | 46% | 12 | 4% |" | src/intake_desk/evals.py:17 | python -m intake_desk.cli eval, and the live table
- "| `v2-red-flag-screen` (production) | 79% | 4 | 4% |" | src/intake_desk/evals.py:17 | python -m intake_desk.cli eval, and the live table

## Not run

- A real model gateway locally: none here. Ask live model was pressed on the live page.
- Python 3.11 itself: the commands were run on 3.13.

## Pictures

pending

## Unsure

none
