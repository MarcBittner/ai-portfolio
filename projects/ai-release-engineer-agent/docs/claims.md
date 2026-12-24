# Claims

- "**Code decides what is wrong and what to change.** Five kinds of finding and the rebuild counts come from rules over the input files." | src/releng/detect.py:23 | `python -m releng`: 5 findings in 14 packages
- "**Approval comes before apply.** Apply is refused for a change that is not approved, and Approve is refused for a change the gate blocks." | src/releng/planner.py:225 | live: Apply on C1 refused; Approve on X1 refused with the gate reasons
- "**Model text passes a simple filter.** A draft the filter rejects is replaced by a template." | src/releng/note.py:73 | `python -m releng.evalrun`: ungrounded model text rejected True; a live draft with a wrong sentence passed the filter
- "**The answer key lists traps.** It names packages that must not be flagged, and the detectors are also scored on changed copies of the sample." | src/releng/evalrun.py:1 | `python -m releng.evalrun`: decoys none flagged, mutated environments 100%
- "It proposes moving the 5 packages that have a newer version." | src/releng/planner.py:189 | live: X1 moves 5 packages
- "Press **Analyze** on a fresh page. Five findings appear, each with its evidence, then five proposed changes with a lockfile diff, a lockfile check and the number of packages that would rebuild." | src/releng/planner.py:177 | pressed Analyze on the live app

## Not run
- none: Try it was walked on the live app; the commands ran on a copy of the folder (21 tests passed).

## Pictures
- pending, added by the picture script

## Unsure
- none
