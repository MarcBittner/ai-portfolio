# Claims

- "Both policies face the same departures." | src/swarm_rehearsal/rehearsal.py:88 | pytest test_model_learns_and_runs_repeat_exactly; read build_fleet
- "The model really trains." | src/swarm_rehearsal/model.py:30 | live demo accuracy and loss curve; pytest
- "A damaged checkpoint is skipped." | src/swarm_rehearsal/store.py:50 | Corrupt the newest checkpoint on the live demo: skipped, round 20 restored
- "The same plan does not apply twice." | src/swarm_rehearsal/fleet.py:75 | A second operator applies the same plan on the live demo

## Not run

Nothing.

## Pictures

Pending: a script adds them.

## Unsure

Nothing.
