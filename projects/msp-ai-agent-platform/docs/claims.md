# Claims

- "Code decides whether a call runs, waits or is denied." | src/msp_agent/gate.py:75 | live walk of all three customers: allow, needs_approval and deny each seen
- "A password reset or mailbox grant that passes those checks is queued." | src/msp_agent/gate.py:89 | live walk: queued as A-1 and A-2
- "Users are matched by first name, so a ticket about a stranger can be queued for the wrong account or with no user." | src/msp_agent/gate.py:21 | local: "Reset the password for Maria Lopez" queued with no user; "Ana Gomez" resolves to the listed Ana
- "A proposed call is checked against the directory." | src/msp_agent/gate.py:54 | a proposal with a list as user raises an error (read by a second reader)
- "A proposed call is checked against the directory." | src/msp_agent/gate.py:54 | tests/test_core.py test_model_proposals_must_name_real_things passed; live ticket with the box ticked was routed by the small fallback model
- "A configuration is marked READY only after its checks pass." | src/msp_agent/config.py:19 | live: Harbor READY, Lakeside BLOCKED; eval mutated configs all blocked
- "Other customers: a ticket that contains another customer's full name is denied." | src/msp_agent/gate.py:26 | local: ticket naming Lakeside Credit Union under Harbor gave cross_tenant

## Not run

- `./run.sh setup`: this machine's python3 cannot make a venv, so the same venv and `pip install -e ".[dev]"` were made with uv. `test` (18 passed) and `eval` (gate_pass true) were run through run.sh; `serve` was not run for this project, the live address was walked instead.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
