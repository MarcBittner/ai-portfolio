# Claims in the README of network-change-and-maintenance-planner

- "It is rejected: the serving tenant's busiest leaf would run at 83% outside its quiet window." | src/netchange/change.py:139 | walked on the live address with a headless browser, 2026-12-24: "Inference serving runs at 83% of uplink outside its quiet window"
- "Code decides and the model explains." | src/netchange/change.py:116 | read change.py and triage.py; no model call in either
- "One cause must stand alone." | src/netchange/triage.py:191 | read the branch; python -m netchange.evaluate passes
- "The second opinion is picked from a list." | src/netchange/llm.py:108 | walked on the live address with a headless browser, 2026-12-24: the model said optic_degraded, page showed agrees
- "An action waits for a person." | src/netchange/actions.py:44 | walked on the live address with a headless browser, 2026-12-24: proposal stayed "proposed" until Approve; audit row added
- "The rollback is built from the plan." | src/netchange/plan.py:87 | walked on the live address with a headless browser, 2026-12-24: rollback-roundtrip gate passed; read roundtrip_ok
- "Load rule: above 75% of uplink is tight and above 100% is congested, which rejects." | src/netchange/fabric.py:7 | HEADROOM_OK = 0.75, printed as a percentage; read the branch in change.py

## Not run

- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
