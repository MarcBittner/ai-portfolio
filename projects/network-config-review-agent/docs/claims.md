# Claims in the README of network-config-review-agent

- "Code finds the problems and the model explains." | src/netreview/llm.py:46 | read the branches; the live finding showed a small fallback model's explanation
- "A change is simulated before you decide." | src/netreview/checks.py:350 | walked on the live address with a headless browser, 2026-12-24: "8 of 8 flows hold after the change"
- "A change that breaks one of the eight flows is blocked." | src/netreview/checks.py:371 | read the branch; live two-problem node: conntrack change blocked on memory
- "Approval comes before apply." | src/netreview/session.py:104 | walked on the live address with a headless browser, 2026-12-24: Apply was disabled before Approve; read the server branch
- "A finding points at lines." | src/netreview/checks.py:71 | walked on the live address with a headless browser, 2026-12-24: evidence buttons listed line numbers
- "The bigger connection table is blocked: about 380 MB against a budget of 102 MB." | src/netreview/checks.py:17 | walked on the live address 2026-12-24: "table growth costs about 380 MB, over the 102 MB budget"

## Not run

- The Run it block was run on a copy, with the virtualenv made by uv because this machine lacks the venv module.

## Pictures

pending: a script adds docs/main.webp and docs/after.webp later

## Unsure

none
