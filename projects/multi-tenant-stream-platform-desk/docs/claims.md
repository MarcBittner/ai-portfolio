# Claims

- "Recovery is compared with a run that did not crash." | src/mtspd/engine.py:67 | local walk of step 1; tests passed
- "Reserved slots contain a burst." | src/mtspd/tenancy.py:26 | local walk of step 2: 1 of 3 tenants paged under quota, 3 of 3 under the shared queue
- "The limit: in the sample the bursting team then falls further behind than in the shared queue." | src/mtspd/tenancy.py:26 | local walk: worst lag 39 s under quota, 24 s shared
- "A page needs both windows burning." | src/mtspd/ops.py:14 | tests passed
- "The Terraform review is text rules." | src/mtspd/iac.py:40 | risky sample with the checkpointing line removed raised no checkpoint finding; a second reader got approval from comment lines and an error from a lone role policy

## Not run

- `./run.sh setup`: this machine's python3 cannot make a venv, so the same venv and install were made with uv. `test` (13 passed) and `serve` were run through run.sh.
- No live address answers (404). The Try it steps were done on a local server.

## Pictures

None: there is no live demo to take them from.

## Unsure

Nothing.
