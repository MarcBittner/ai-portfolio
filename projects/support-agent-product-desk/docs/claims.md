# Claims

- "The server holds the publish gate." | src/agentdesk/api.py:147 | pytest test_rule_that_breaks_a_working_conversation_is_blocked; live demo money rule showed broke
- "A rule set that breaks a passing test conversation, or fixes none, is refused." | src/agentdesk/engine.py:65 | POST /api/publish with each trap rule in pytest
- "Shipped waits for the change." | src/agentdesk/api.py:168 | pytest test_project_ships_only_after_its_change_is_live
- "A project tied to a rule cannot be moved to Shipped until the rule is published." | src/agentdesk/api.py:168 | same test
- "The agent is a script." | src/agentdesk/engine.py:20 | read respond; live demo states no model is called
- "The ranking weights are on screen." | src/agentdesk/engine.py:134 | Roadmap tab on the live demo

## Not run

Nothing.

## Pictures

Pending: a script adds them.

## Unsure

Nothing.
