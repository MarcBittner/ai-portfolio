# Claims

- "Code recomputes each priority." | src/gate/domain.py:79 | python -m gate.evaluate: 9/9
- "The score is not enough for P1." | src/gate/domain.py:52 | bad proposal score-only rejected
- "So an exploited flaw marked unreachable and scored under 9 is P4." | src/gate/domain.py:52 | called prio() with those values: P4
- "A rejected model answer is not used." | src/gate/engine.py:46 | tests/ with the stub gateway
- "Customer-run installs change the plan." | src/gate/domain.py:109 | Run it on the first case: advisory on f1 and f3
- "**Bad proposals:** five wrong triages written by hand, to try against the checks." | src/gate/domain.py:121 | counted BAD_PROPOSALS
- "**State:** one audit list shared by all visitors." | src/gate/api.py:18 | read /api/audit, no filter by visitor

## Not run

- Try it on a live address: there is none (the demo is offline). The steps were run against a local server in headless Chromium.
- Nothing in Run it: the commands were run in a copy of the folder.

## Pictures

- Pending.

## Unsure

- Nothing listed.
