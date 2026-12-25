# Claims

- "A verifier step judges candidates." | src/platsec/agent.py:95 | eval: verifier on 12 reported with no decoys, off 15 reported with 3 decoys
- "A guard sits outside the model." | src/platsec/guard.py:36 | live: other cluster and /vault/kms/keys blocked, /k8s/pods allowed
- "The limit: the path rule compares plain text, an encoded slash gets past it to the excluded key store, and the replay address is not guarded." | src/platsec/guard.py:36 | local: /vault/kms%2Fkeys was allowed and returned the simulated key material
- "The threat model comes from rules." | src/platsec/threatmodel.py:33 | live walk: threat model shown after the run

## Not run

- `./run.sh setup`: this machine's python3 cannot make a venv, so the same venv and install were made with uv. `test` (30 passed) and `eval` were run through run.sh; `serve` was not, the live address was walked instead.

## Pictures

Pending: main.webp and after.webp are added by a later script.

## Unsure

Nothing.
