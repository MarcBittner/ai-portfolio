# Claims checked for the README

- "The gate decides a release, and the model only comments." | src/cmrp/reviewer.py:17 | on the live demo the model proposed PROMOTE on tiny and was shown as overruled
- "A batch that fails the data contract is not trained on." | src/cmrp/pipeline.py:117 | pressed bad_units: blocked, no new version
- "A version is promoted only if the gate checks pass." | src/cmrp/pipeline.py:125 | pressed tiny: rejected, champion unchanged
- "A graph edge is kept only if it survives resampling." | src/cmrp/causal.py:83 | read discover(); tiny showed stability below 1
- "Drift fires on two changed links or a shifted column." | src/cmrp/pipeline.py:174 | pressed Check drift on regime_b: fired with three edge changes; read the fired rule

## Not run

- The server on port 8080: run on another port with the same command.

## Pictures

pending

## Unsure

nothing
