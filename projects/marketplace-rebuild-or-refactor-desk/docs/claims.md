# Claims

- "Code decides the calls." | src/rrdesk/plan.py:19 | pytest test_calls_follow_evidence; live calls matched; probe: a tenancy note reads as "unclear".
- "The model's quote is checked against the note." | src/rrdesk/notes.py:32 | probe: quote "hand" refused, label "structural" with quote "by hand" shown.
- "Audit work goes first." | src/rrdesk/plan.py:38 | live roadmap listed three SOC 2 fixes first; Cut to 8 showed blocked.
- "The model memo is checked for figures." | src/rrdesk/llm.py:60 | probe: "It costs nine hundred million. Blocked." and "We will not miss anything" passed.
- "Six areas with their call, delivery numbers, cloud cost and SOC 2 gaps" | src/rrdesk/data.py:5 | counted six areas; live table.
- "Capacity: by default a quarter of the engineers do platform work." | src/rrdesk/data.py:52 | PLATFORM_SHARE 0.25; live showed 9 of 36.
- "Eval: the reader gets 14 of 15 labelled notes right, and tests require at least 85%." | src/rrdesk/evaluate.py:8 | python -m rrdesk.evaluate printed 14 of 15.

## Not run

- The `LLM_GATEWAY_URL` route was not run locally. The live demo's model wrote the memo in step 4.

## Pictures

Pending; a script adds docs/main.webp and docs/after.webp.

## Unsure

None.
