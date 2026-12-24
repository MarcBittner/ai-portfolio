# Claims

- "Code picks the cause." | src/slodesk/agent.py:181 | pytest and eval passed; live page step 1
- "Model wording is screened." | src/slodesk/api.py:74 | read the rule
- "Changing production waits for approval." | src/slodesk/actions.py:63 | live page: refused, then approved
- "A quiet answer is possible." | src/slodesk/agent.py:19 | live page step 3; eval no_action_correct 1.0
- "The log is chained by hash." | src/slodesk/actions.py:30 | live page: chain verified
- "14 days of synthetic pages, triaged by the same agent" | src/slodesk/oncall.py:1 | live page On-call load
- "Six hypotheses are tested against required and optional checks; if none holds, the answer is to escalate." | src/slodesk/agent.py:1 | live page listed six; read the inconclusive branch
- "six causes with eight seeds each, plus evidence, approval, runbook and retrieval checks." | src/slodesk/evaluate.py:13 | eval run: 48 incidents, gates pass
- "12 sections searched by keyword ranking." | src/slodesk/runbooks.py:1 | eval printed 12 runbook questions; read

## Not run

- None of the five Try it steps: walked on the live address with Chromium on 2026-12-24.

## Pictures

- Pending, a script adds them.

## Unsure

- Nothing.
