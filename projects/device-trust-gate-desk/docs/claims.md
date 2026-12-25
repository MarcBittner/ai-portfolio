# Claims

- "The model does not decide." | src/device_gate/checks.py:66 | served without a gateway: decisions, priorities and actions identical to the live page with a model
- "Plain code turns check results into allow, step-up or block, and picks priorities and actions." | src/device_gate/checks.py:85 | ./run.sh eval: 15 of 15 sign-in decisions, all gates PASS
- "Unless the gateway labels a note offline, code swaps it for a template if it has a listed word for a check not on the ticket." | src/device_gate/remediate.py:68 | ./run.sh test (test_note_validator, test_gateway_tier) 49 passed
- "Some findings are dropped for a stated reason." | src/device_gate/checks.py:100 | Scan the fleet: three findings dropped, each with a reason
- "A ticket needs a listed approver." | src/device_gate/gate.py:97 | API: omar.haddad and nobody got 403; priya.nair without a reference got 400 on a financial reporting ticket
- "The audit log is hash chained." | src/device_gate/gate.py:57 | test_audit_chain_detects_tamper passed
- "Each entry stores a hash covering the one before, so changing its text without new hashes breaks the check." | src/device_gate/gate.py:27 | same test
- "You see 14 raw findings, 11 verified and 3 dropped: two for a laptop whose owner is on leave, one covered by a dated exception." | src/device_gate/data.py:72 | Chromium on the live address and locally
- "Eight tickets open." | tests/test_core.py:47 | same run
- "You see 8 sign-in pairs blocked, 2 asked for a second step and 25 allowed." | src/device_gate/gate.py:135 | step 4 on the live address after steps 1 to 3
- "Top tier apps check all six, the middle tier the first four, and the low tier the first two." | src/device_gate/checks.py:7 | read; test_signin_decisions passed
- "With the second pass precision is 1.0; without it, 0.786." | src/device_gate/evaluate.py:14 | ./run.sh eval printed 1.0 and 0.786

## Not run

- Dockerfile: not built.
- Local run with a model gateway: none available. The live address did answer with a model.

## Pictures

Pending: docs/main.webp and docs/after.webp are added later by a script.

## Unsure

Nothing.
