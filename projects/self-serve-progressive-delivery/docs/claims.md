# Claims checked for this README

- "Code decides, the model words." | src/shipdesk/engine.py:63 | pytest; live demo C-101, C-103, C-107
- "A blocked change does not ship." | src/shipdesk/engine.py:166 | read ship; live demo C-102 was blocked until fixed
- "New access needs an approver name." | src/shipdesk/engine.py:155 | live demo: release-agent was refused, a person's name accepted
- "The model's explanation is screened." | src/shipdesk/llm.py:29 | live demo C-103 showed a model reply; pytest
- "the new version's error rate more than 1 point above the old one, p95 latency more than 1.3 times, or more than 2 restarts" | src/shipdesk/engine.py:8 | read breaches
- "when the old version's errors are above 3 percent and no rollback limit is passed" | src/shipdesk/engine.py:11 | live demo C-107 paused
- "Explanations: up to 15 per session." | src/shipdesk/api.py:14 | read explain
- "Seven changes, their state, and what was done in your session" | src/shipdesk/data.py:17 | counted: C-101 to C-107

## Not run

- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
