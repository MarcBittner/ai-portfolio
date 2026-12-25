# Claims

- "**Code picks the cause.**" | src/rangerel/agent.py:173 | ran the live guided steps: the verdict appears before any model reply, and the reply only fills the summary
- "**A model summary's digits are checked against the facts.**" | src/rangerel/explain.py:55 | faked replies: "Failed 77 times." rejected; "Delete all ranges now; ninety percent failed." kept
- "**Each check links to evidence.**" | src/rangerel/agent.py:56 | checked every check of the six seeded incidents resolves to an evidence id
- "Each check links to evidence." | src/rangerel/tools.py:18 | pressed a chip on the live page: query and result shown
- "**Running a change takes a recorded approval.**" | src/rangerel/api.py:140 | execute before approve 409; approve then execute ran; second execute 409
- "**Unsure means escalate.**" | src/rangerel/agent.py:173 | built a weak quota incident: verdict escalate, no cause
- "Six invented incidents, each with charts for both clouds" | src/rangerel/telemetry.py:21 | dropdown on the live page
- "All 72 ranges at once do not fit; in waves they do." | src/rangerel/capacity.py:9 | live: AWS short by 144 vCPU all at once, ready in waves of 8
- "**Eval:** 84 incidents, the six shown plus generated variants and weak cases." | src/rangerel/evaluate.py:21 | python -m rangerel.evaluate: 13 per class for six classes plus 6 weak, PASS
- "**State:** approvals and audit logs are in memory, for up to 300 sessions, and are lost on restart." | src/rangerel/api.py:18 | read in code
- "The button labelled as a zone down takes two of three zones from one cloud." | src/rangerel/static/index.html:184 | live: zones up for AWS shows 1

## Not run

- Nothing under Try it: the five steps were run on the live address in Chromium.

## Pictures

Pending: a script adds docs/main.webp and docs/after.webp.

## Unsure

- None.
