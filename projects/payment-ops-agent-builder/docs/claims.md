# Claims

- "Rules decide and the model summarises." | src/opsagents/agent.py:50 | live: 3 of 4, then 4 of 4 after adding a rule
- "Publishing needs the tests to pass." | src/opsagents/api.py:125 | live: publish after 4 of 4; pytest ran
- "Code limits money and signatures." | src/opsagents/agent.py:56 | live: INV-203 needed approval over $100.00
- "A model note is filtered." | src/opsagents/llm.py:35 | read check(); live note shown
- "A refund or fee over the team limit waits, the limit cannot exceed $500, and card blocks and merchant decisions wait for a person." | src/opsagents/playbook.py:9 | read OUTCOMES and agent.py
- "A write is recorded under the case and operation, so a repeat of it is not recorded again." | src/opsagents/connectors.py:56 | live: one row per case in writes
- "Privacy: workspaces are held in memory, up to 200, under an id the browser makes." | src/opsagents/api.py:19 | read api.py
- "It says 3 of 4 pass: under INV-102 the agent would refund a card hold." | src/opsagents/playbook.py:100 | live
- "Press **Run test cases** again, which says 4 of 4 pass." | src/opsagents/api.py:112 | live

## Not run

- `pip install -e ".[dev]"`, `uvicorn` as printed: dependencies installed with uv; pytest ran with PYTHONPATH=src.

## Pictures

pending

## Unsure

none
