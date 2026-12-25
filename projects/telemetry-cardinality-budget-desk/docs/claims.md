# Claims

- "Savings are worked out by code, not taken from the model." | src/cardbudget/rules.py:96 | live demo Ask the advisor: series and cost tables follow the rules
- "A rule that takes data away from a declared alert or dashboard is blocked." | src/cardbudget/rules.py:54 | live demo: model proposal and "Try a rule that blinds the pager" both blocked
- "A rule that drops the namespace label is blocked." | src/cardbudget/rules.py:62 | pytest, eval gate unsafe 6/6
- "Approval needs a name and the hash of the rules on screen." | src/cardbudget/service.py:96 | pytest test_approval_needs_a_name_the_reviewed_hash_and_a_safe_rule
- "Digit groups in a leader summary are compared with the incident facts, and a new one brings in a template." | src/cardbudget/llm.py:61 | live demo: "reply rejected (stated a number not in the facts), template shown"
- "Lists the alerts and dashboards the check protects" | src/cardbudget/fleet.py:80 | live demo table

## Not run

None of the Try it steps.

## Pictures

Pending.

## Unsure

Nothing.
