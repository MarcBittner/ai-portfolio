# Claims

- "A model suggests one check, code decides." | src/firstline/agent.py:74 | live runs: one check chosen by the model per page; pytest test_model_pick_is_validated
- "The write-up must point at real evidence." | src/firstline/agent.py:132 | pytest test_invented_citation_is_rejected; live run showed a cut-off sentence passing
- "Acting alone needs a long record." | src/firstline/agent.py:16 | trust table: 64 pages L3, 7 pages L0
- "The rule is a 95% lower bound on confirmed past pages: 70% to roll back with approval, 82% to act alone." | src/firstline/agent.py:16 | read the thresholds
- "A wrong rollback on record limits a team to proposals." | src/firstline/agent.py:25 | read the branch; no sample team has one
- "Proof has a bar." | src/firstline/agent.py:47 | live page-105: no cause
- "The leading cause needs a score of 5 and a lead of 3." | src/firstline/agent.py:9 | read the constants
- "The checks appear with who chose each one, severity goes from SEV3 to SEV2, and the rollback is marked executed (simulated) with no human woken." | src/firstline/agent.py:108 | live page-101
- "Six invented alerts to investigate" | src/firstline/incidents.py:49 | live app
- "Runs all six alerts through the planner and compares with the known answers" | src/firstline/evaluate.py:8 | python -m firstline.evaluate: 6/6
- "A model analysis needs an id written like [e1] that supports the cause, and ids written that way must exist." | src/firstline/agent.py:132 | read the pattern and the checks; a second reader tried stub replies
- "Up to six checks." | src/firstline/agent.py:11 | read the constant; page-105 ran six
- "At most two model calls per run." | src/firstline/agent.py:145 | read: one for the check, one for the analysis

## Not run
- `pip install -e '.[dev]'` was run as installs into a fresh environment, with tests and eval from the source folder.
- The server was not started locally for the steps; they were done on the live address.

## Pictures
pending

## Unsure
none
