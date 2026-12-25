# Claims

- "Code chooses the backup and checks the log chain." | src/pitrdesk/planner.py:28 | `PYTHONPATH=src python -m pitrdesk.evaluate`: gate pass
- "It takes the usable backup that reaches furthest, newest on a tie." | src/pitrdesk/planner.py:51 | read the code
- "A model note must name the plan's backup and recovery minute." | src/pitrdesk/narrate.py:44 | live page: note accepted; it said recovery had completed
- "A model's proposed settings are recalculated." | src/pitrdesk/narrate.py:80 | live page incident 5: model proposal rejected
- "Approving only records an entry." | src/pitrdesk/api.py:100 | live page: "recorded (simulated, nothing was executed)"
- "No command is run." | src/pitrdesk/api.py:100 | read the code: commands are strings
- "Restore runs at 150 MB a second for each job, replay at 12 times real time, plus 10 minutes of checks." | src/pitrdesk/planner.py:8 | read the code

## Not run

- Docker image: not built.

## Pictures

- pending

## Unsure

- none
