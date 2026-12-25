# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "1. Press **Analyze**. You see 7 findings (3 critical, 3 high, 1 medium), coverage by family and a drift report." | src/secbase/rules.py:29 | live demo: 7 findings, 3 critical, 3 high, 1 medium
- "**Code finds and ranks.** Rules in code raise the findings, build the options and recommend one." | src/secbase/remediate.py:44 | live demo agent steps; pytest 26 passed
- "**A note is checked for new digits.** A reply with a run of digits that the facts do not hold is replaced by the facts as written." | src/secbase/llm.py:34 | read in code; pytest
- "**A wide change is refused.** The gate blocks an option that disrupts more than 50 properties, touches more than 1 service or cannot be reversed." | src/secbase/remediate.py:113 | live demo: Approve on the blocked option refused
- "**A person decides.** An approval needs a name of two or more characters." | src/secbase/actions.py:35 | live demo approval with a name; pytest
- "The change is applied in the simulation, 6 findings are left and an audit entry is added." | src/secbase/actions.py:35 | live demo: 6 findings left, one audit row

## Not run

None.

## Pictures

Pending: added later by a script.

## Unsure

None.
