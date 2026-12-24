# Claims

- "**Code gives the verdict.** A weighted score over fixed tool results decides malicious or benign." | src/socboard/agent.py:43 | live: A-031 scored 0, benign at 0.43; the second opinion disagreed and the route stayed
- "**The evaluation can fail.** Each label comes from the scenario that made the alert, and one kind of incident has no visible signal." | src/socboard/data.py:26 | live: at 0.40 three session token alerts closed wrongly
- "**A sign-off needs a name.** A determination with an empty name is refused." | src/socboard/api.py:84 | live: Confirm threat with an empty box was refused
- "**The gate shows its parts.** Missed threats, mitigations, runbooks and cost are computed from the current data." | src/socboard/api.py:108 | live: gate not ready at 0.40, ready at 0.60
- "Drag **Review threshold** down to 0.40. The evaluation table shows three threats closed wrongly at that level, and none at 0.60." | src/socboard/evaluate.py:8 | live: table rows 0.4 = 3 and 0.6 = 0
- "**Alerts:** 33 alerts from 11 kinds of incident, three of each, most of them alike." | src/socboard/data.py:30 | live eval table: of 33

## Not run
- `pip install -e ".[dev]"` was not run here; the tests ran from the copy with the same dependencies (11 passed).

## Pictures
- pending, added by the picture script

## Unsure
- none
