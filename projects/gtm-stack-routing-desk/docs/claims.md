# Claims

Run on a local copy, Python 3.11 and Node 22. pytest: 10 passed. Vitest: 3 passed. "Stub" is a small local server that answers `/v1/chat/completions` with a text of our choice.

- "An answer with a number that is not in the data is thrown away." | src/gtmdesk/ai.py:74 | stub: "You save $106,001." was refused, "You save $106,000." was shown
- "Limit: a real number in the wrong place passes, and so does a number in words." | src/gtmdesk/ai.py:74 | stub: "Total spend is $106,000." and "one hundred thousand dollars" were shown
- "The model may not cut a tool you keep." | src/gtmdesk/ai.py:20 | stub: "Cut Contact enrichment." was refused, "Get rid of Contact enrichment." was shown
- "A list of tools without an owner is checked name by name." | src/gtmdesk/ai.py:82 | stub: "Contact enrichment." was refused, the three right names were shown
- "The calls and totals are made by rules, not by the model." | src/gtmdesk/stack.py:12 | read in the code; the calls and totals appear with no model connected
- "In the **Call** column, set Attribution dashboard to **Keep**." | web/src/Stack.tsx:20 | done in the app: $106,000 to $84,000
- "On **Tool stack**, read the savings: $106,000 a year." | src/gtmdesk/stack.py:44 | seen in the app
- "The savings drop to $84,000." | tests/test_desk.py:17 | seen in the app; $106,000 - $22,000
- "Under today's rules 33% of qualified leads are reached within the agreed time (the SLA), 4 sit unassigned, and pipeline is $368,000." | src/gtmdesk/routing.py:66 | seen in the app
- "The share rises to 62%, unassigned falls to 0, and pipeline reaches $1,002,000." | src/gtmdesk/routing.py:66 | seen in the app with the four boxes ticked
- "A call for each of 14 tools: keep, cut, consolidate or fix, with the reason and the cost" | src/gtmdesk/data.py:5 | the page says "across 14 tools"

## Not run

- The live address: this network refuses it. The Try it steps were done in a browser on a local copy, without a model.
- A real language model: the stub stood in for it.

## Pictures

- Pending: `docs/main.webp` (Tool stack) and `docs/after.webp` (Lead routing and SLAs with the four rules on).

## Unsure

- Nothing left.
