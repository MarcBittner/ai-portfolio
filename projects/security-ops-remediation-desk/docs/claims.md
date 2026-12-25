# Claims checked for this README

- "Code scores, the model words." | src/secopsrem/triage.py:72 | python -m secopsrem.evaluate; live demo signal table
- "Containment waits for an approval." | src/secopsrem/actions.py:53 | live demo: Apply without approval was refused
- "At most three devices are isolated." | src/secopsrem/store.py:14 | pytest; read propose and apply
- "Digits in a model note are checked." | src/secopsrem/triage.py:122 | live demo: the simulated wrong note was replaced by the template
- "A risky policy is stopped." | src/secopsrem/policy.py:89 | live demo: Downloads sample rolled back at early, no-canary sample refused
- "A policy must start with the canary ring, and a ring that breaks more than 10% of its devices halts it." | src/secopsrem/policy.py:12 | live demo rollout and refusal
- "The canary ring passes, the early ring breaks a third of its devices" | src/secopsrem/policy.py:89 | live demo showed 4 of 12, 33%

## Not run

- A real model gateway outside the live demo.
- Docker image: not built on purpose.

## Pictures

Pending, added by script.

## Unsure

None.
