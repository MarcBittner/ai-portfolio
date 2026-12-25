# Claims

- "**Code decides what is blocked.** Findings, approvals and rollbacks come from plain functions, and the model's text is not an input to them." | src/relgate/pipeline.py:78 | walked Risky shortcut and Bad model rollout on the live address: refused and rolled back
- "The limit: the rules read only the plan fields and request text they were written for." | src/relgate/policies.py:92 | read policies.py
- "**The summary gets a few text checks before you see it.**" | src/relgate/agent.py:76 | python -m relgate.evaluate: guards ok
- "They look at length, rule ids and numbers, and a reply that fails one is swapped for a template." | src/relgate/agent.py:110 | pytest test_ungrounded_reply_is_replaced
- "The limit: they are pattern matches, so other false statements and oddly written ids pass." | src/relgate/agent.py:81 | second reader: an id wrapped in underscores was accepted
- "**The change description is not sent to the model.**" | src/relgate/agent.py:53 | pytest test_request_text_never_reaches_the_model
- "The limit: the title, addresses and actions come from the request." | src/relgate/agent.py:54 | read facts()
- "**It runs with no model.**" | src/relgate/agent.py:106 | pytest test_api_walk: summary tier offline
- "With no gateway set, a template writes the summary and a rule of thumb picks the drill." | src/relgate/agent.py:107 | pytest test_api_walk

## Not run

- Try it steps were run on the live address. The `uvicorn` command was run locally on another port.

## Pictures

- Pending.

## Unsure

- Nothing.
