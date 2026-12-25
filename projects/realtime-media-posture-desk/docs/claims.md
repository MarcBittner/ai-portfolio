# Claims

For the reviewer: each line is a sentence of the README, where the code backs it, and what was run.

- "1. Press **Analyze**. You see 10 findings (3 critical, 5 high, 2 medium), each with a fix deadline." | src/rmposture/rules.py:16 | live demo: 10 findings
- "Type a name and press it again: 9 findings are left." | src/rmposture/actions.py:35 | live demo: refused with no name, then 9 findings left
- "**Code decides, the model narrates.** Findings, fixes, gates and probe results come from code. A model only words a note or a reply when asked." | src/rmposture/api.py:145 | live demo probe with no model; pytest 41 passed
- "**Caller speech is untrusted.** With the guardrail set to block, flagged sentences are withheld from the model." | src/rmposture/guard.py:58 | live demo after approving the guardrail fix: 2 withheld
- "**Credentials are the second wall.** If flagged text reaches the model, a tenant condition on the agent role makes the probe show the other customer's data refused." | src/rmposture/guard.py:43 | live demo: blocked iam after the role fix
- "**A wide change is refused.** An option is blocked if it disrupts more than 1 service or more than 1 tenant, or cannot be reversed." | src/rmposture/fixes.py:138 | live demo: Approve on role deletion refused

## Not run

The model button and Explain with model were not pressed.

## Pictures

Pending: added later by a script.

## Unsure

None.
