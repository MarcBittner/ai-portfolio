# Claims

- "The bench runs the compiled code." | src/benchgate/bench.py:19 | python -m benchgate throttle: 78.45 A, blocked
- "The web app reuses unchanged targets." | src/benchgate/build.py:35 | live build table showed reused
- "Runs, approvals and downloads are checked by role." | src/benchgate/access.py:14 | live: approve and controlled download refused
- "The author cannot approve." | src/benchgate/api.py:118 | pytest approval rules
- "Log entries are chained." | src/benchgate/access.py:40 | read intact()
- "Each entry carries the hash of the one before." | src/benchgate/access.py:40 | live audit: hash chain intact
- "Picks one of six changes and lets you edit four controller settings." | src/benchgate/pipeline.py:1 | python -m benchgate over all six
- "Overshoot 8%, settle time 1 s, peak current 46 A in the speed step, and recovery overshoot 15% after the propeller is freed." | src/benchgate/bench.py:16 | read LIMITS
- "Reset bench clears them, and so does the next run after 50." | src/benchgate/api.py:18 | read

## Not run

- none

## Pictures

- pending

## Unsure

- none
