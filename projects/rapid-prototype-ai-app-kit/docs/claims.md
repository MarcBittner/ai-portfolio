# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "With the sample brief, the plan has 10 engineer-weeks of work against 11.2 available, after SOC 2 evidence collection moved past launch." | src/proto_kit/decide.py:147 | live demo: 10 against 11.2, SOC 2 evidence collection moved
- "**Rules make the plan.** Facts, stack, risks, capacity and checklist come from code that reads the brief." | src/proto_kit/decide.py:288 | pytest 34 passed; live demo ask-the-model left the plan unchanged
- "**The summary is checked for numbers.** A model summary without the digits of the risk count and both effort figures is not shown." | src/proto_kit/suggest.py:44 | live demo: a model summary was rejected by the validator
- "**A model risk must quote the brief.** The quote has to appear in the brief that was asked about, and a person adds it." | src/proto_kit/suggest.py:29 | pytest made-up quote and guard cases; live demo suggestion with quote found
- "**A short plan says so.** When the work does not fit after the allowed cuts, the risk list states how many engineer-weeks are missing." | src/proto_kit/decide.py:184 | pytest test_infeasible_plan_says_how_short
- "A write is refused with 403, and another client's workspace answers 404." | src/proto_kit/store.py:88 | live demo step 4; pytest
- "The server keeps 200 sessions in memory, and undo goes back 20 changes." | src/proto_kit/store.py:12 | read in code

## Not run

None.

## Pictures

Pending: added later by a script.

## Unsure

None.
