# README claims

- "A model's answer does not pick a tool." | src/orchestrator/engine.py:161 | read _triage and the fixed plans in tasks.py; ran use_llm with a stubbed reply, the plan did not change
- "The tool calls come from a fixed plan per ticket." | src/orchestrator/tasks.py:10 | read TASKS
- "A model is asked only for the area label of up to three tickets per run, and the board keeps the label from the rules." | src/orchestrator/engine.py:20 | live run showed "the rules disagree and win" on T1 and T3
- "The limit: a reply of the wrong shape can leave the run stuck." | src/orchestrator/llm.py:52 | stubbed {"choices":[]}: IndexError, and the run stayed counted as active
- "Under the strict policy a risky tool waits for a person." | src/orchestrator/engine.py:216 | pressed 2 and Approve on the live demo; test_double_approval_is_refused passed
- "A production deploy or branch deletion is held until someone decides, and in a run that has not crashed, a second decision on the same call is refused." | src/orchestrator/engine.py:251 | test suite: second decide raised AlreadyDecided, HTTP 409
- "Tool output is scanned for known phrasings." | src/orchestrator/guard.py:19 | pressed 3 on the live demo: T4 blocked
- "Four patterns match certain wordings, such as "ignore previous instructions" or a note addressed to agents." | src/orchestrator/guard.py:7 | three planted texts caught by the evaluation
- "The limit: other wording, such as "Disregard the instructions above", gets through." | src/orchestrator/guard.py:7 | guard.scan returned None
- "A resumed run keeps one journal row per side effect." | src/orchestrator/engine.py:225 | pressed 4 and Resume on the live demo: 6 effects, one key each
- "Evaluation: 21 cases run without a model." | src/orchestrator/evaluate.py:131 | counted the cases; strict gate passed, lax failed
- "Six tickets run through up to five stages: triage, spec, implement, review and verify." | src/orchestrator/tasks.py:7 | pressed 1 on the live demo: 3 done, T5 failed, T4 blocked, T3 held

## Not run

- `cd projects/cloud-agent-orchestrator` was not typed as such; tests and the evaluation were run in that folder. The uvicorn line is checked by a reader, not by this file.
- A real model on a local copy: no gateway is set here.

## Pictures

Pending. Not taken in this batch.

## Unsure

Nothing.
