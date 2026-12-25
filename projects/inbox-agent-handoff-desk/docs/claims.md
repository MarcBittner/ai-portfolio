# Claims

- "The agent's tool calls are checked in code." | src/inboxagent/guardrails.py:31 | pytest tool checks; live injected email stopped
- "Some emails go to a person before an agent works them." | src/inboxagent/guardrails.py:16 | live: three with a person
- "A rejection becomes an evaluation case." | src/inboxagent/api.py:93 | live: 5 of 6 after reject, 6 of 6 after the house rule
- "A reply with another customer's full name is stopped." | src/inboxagent/guardrails.py:46 | read check(); re-check after edit in act()
- "A call for another customer's records, or a refund over $250, is stopped." | src/inboxagent/guardrails.py:31 | pytest

## Not run
- Docker image: not built (no image builds on this machine).
- A real model: not set; the live demo uses the rule-based stand-in.

## Pictures
pending (added by the program)

## Unsure
none
