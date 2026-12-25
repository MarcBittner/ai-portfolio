# Claims

Paths are inside this project. "Run copy" is a copy of the project installed with `pip install -e ".[dev]"` on Python 3.13.

- "A statement is marked supported when its cited sources check out." | src/endpoint_diagnosis_grounding_gate/core.py:70 | live: v1 showed three unsupported statements with reasons, v2 two supported
- "The limit: the wording of the statement is not checked." | src/endpoint_diagnosis_grounding_gate/core.py:70 | run copy: verify_claim accepted the text "Entirely false words" with a real reading id
- "The v2-grounded release refuses to diagnose a stale or unknown device." | src/endpoint_diagnosis_grounding_gate/core.py:93 | live: d-codec-44 (190 minutes) and d-ghost-99 refused
- "The limit: the refusal covers the diagnosis, not the action address, which can still run an action on a stale device." | src/endpoint_diagnosis_grounding_gate/core.py:189 | run copy: act on d-codec-44 with one approver returned 200
- "A policy in code, not the diagnosis, decides what an action needs." | src/endpoint_diagnosis_grounding_gate/core.py:49 | live: d-codec-07 needed approval, d-disp-09 needed two
- "A reboot during a live call is denied, and a firmware rollback needs two different approver names." | src/endpoint_diagnosis_grounding_gate/core.py:49 | tests pass; live: "a, a" was rejected for the rollback
- "The limit: names are typed text with no sign-in, "a" and "A" count as two, and no change window is checked." | src/endpoint_diagnosis_grounding_gate/core.py:189 | live: "a, A" executed the rollback
- "Actions the app processes for a known device go into a hash-chained log." | src/endpoint_diagnosis_grounding_gate/core.py:161 | live: entries appeared; read the handler, an unknown device returns before logging
- "A release that fails a gate is marked BLOCK." | src/endpoint_diagnosis_grounding_gate/core.py:224 | live: v1 and v3 BLOCK, v2 SHIP
- "Only v2-grounded passes all four gates." | src/endpoint_diagnosis_grounding_gate/core.py:224 | live table
- "Refused words: questions containing password, credential, wipe, factory reset or secret." | src/endpoint_diagnosis_grounding_gate/data.py:67 | run copy: "passwd" and "factory-reset" were not refused for it

## Not run

- Docker build: no Docker here.

## Pictures

Pending: a script adds main.webp and after.webp.

## Unsure

Nothing.
