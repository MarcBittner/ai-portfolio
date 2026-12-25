# Claims

- "**Code recomputes the figures.** A model's proposal must match code on the processes set aside, the ranking order, and the savings and payback of the first one." | src/gate/domain.py:68 | five bad proposals: each rejected; a live model reply that set aside s1 was rejected
- "**Readiness is a yes or no, not a score.** A process whose data is not ready, or whose security review is open, is left out of the ranking." | src/gate/domain.py:46 | Distribution company on the live demo: o4 and o5 left out
- "**A rejected answer falls back to code.** A proposal in the expected shape that fails a check is shown as rejected with the reason, and code's own shortlist is used." | src/gate/engine.py:36 | live demo, Ask the model first on Services company: rejected, deterministic shown
- "**The engagement plan is written by code.** It names what to build first and what comes next from the accepted shortlist, lists anything to unblock, and ends with a fixed line." | src/gate/domain.py:89 | Run it on the live demo: four plan lines

## Not run

- `python3 -m venv .venv`: ensurepip is missing on this machine, so the environment was made with `uv venv`; the other lines of the block ran.
- The `git clone` line: a copy of the checked-out folder was used.

## Pictures

pending

## Unsure

none
