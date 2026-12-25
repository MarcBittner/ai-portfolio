# Claims

- "Gold tables are built with SQL over validated events." | src/plakehouse/lakehouse.py:17 | Python: build(2) gave silver 560, quarantine 4
- "A row with a missing member, unknown member, unknown opportunity or unknown action word goes to quarantine." | src/plakehouse/lakehouse.py:12 | live page: batch table shows all four rules
- "Each recommended item carries a reason." | src/plakehouse/recommend.py:74 | live page: hybrid and popularity tables
- "Your words never become SQL." | src/plakehouse/lakehouse.py:63 | read the code: four fixed statements and fixed table loads, none built from input
- "A model only words the answer." | src/plakehouse/agent.py:55 | live page: tool chosen by code, answer worded by the model
- "Its text is shown when it shares at least three longer words with the retrieved facts." | src/plakehouse/llm.py:15 | read the code: words of four or more characters
- "The ranking is tested against popularity." | tests/test_core.py:41 | `pytest -q` 8 passed; live evaluation 0.444 against 0.222
- "40 members and 32 opportunities." | src/plakehouse/data.py:27 | range(1, 33) and N_USERS = 40
- "Event weights are view 1, save 2 and apply 3." | src/plakehouse/data.py:16 | read the code
- "Half co-occurrence among similar members, 0.35 tag match and 0.15 popularity." | src/plakehouse/recommend.py:8 | read the code
- "There are 12 passages." | src/plakehouse/data.py:74 | live search note "12 passages"

## Not run

- Docker image: not built.

## Pictures

- pending

## Unsure

- none
