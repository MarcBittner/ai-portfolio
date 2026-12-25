# Claims

- "Code decides what can be approved." | src/paplanner/api.py:86 | risky and empty changes on the Medicare case posted to /api/check came back blocked; approving each answered 409; unknown id answered 404
- "A plan may not remove attached labs or a bridge request." | src/paplanner/domain.py:171 | change removing attached labs was blocked by "attached lab results are not removed"; change dropping a bridge was blocked by "a requested bridge supply is not dropped"
- "The model gets a second try." | src/paplanner/kit.py:65 | chat replaced by a fake: unreadable reply gave 2 tries with feedback; blocked reply gave 2 tries, "Blocked:" feedback, and was returned as blocked
- "It works without a model." | src/paplanner/kit.py:69 | no LLM_GATEWAY_URL and an unreachable URL both gave the rule planner with its note; a reply of `[1]` raised AttributeError (the stated limit)
- "You see four blocking findings: the lab results are missing, a manufacturer card is not allowed with Medicare, the patient would still pay $1,500 a month, and the medicine runs out before the decision." | src/paplanner/domain.py:125 | step 1 on the live address showed Blocking findings 4 with those four lines

## Not run

Every Try it step was run on the live address with a headless browser. The model's answer there varies; on the run it was blocked. The commands under Run it were run from a copy of the folder in a Python 3.11 environment, with the server on another port and without --reload.

## Pictures

Pending.

## Unsure

Nothing kept.
