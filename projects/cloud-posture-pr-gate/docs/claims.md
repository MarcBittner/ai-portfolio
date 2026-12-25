# Claims

- "Rules decide the verdict." | src/posturegate/gate.py:94 | scanned the samples; every rule is critical or high
- "A finding from any of the seven rules fails the change." | src/posturegate/rules.py:249 | ran the eval and tests; each rule is critical or high severity
- "A model fix is re-scanned before it is called accepted." | src/posturegate/gate.py:55 | tests/test_gate.py proposals; a proposal with Resource "*" was accepted, which is the stated limit
- "A wide role with no access log goes to its owner." | src/posturegate/rules.py:123 | python -m posturegate.evaluate: refuses without access log
- "A changed evidence record is detected." | src/posturegate/evidence.py:37 | pressed Try to tamper on the live address: detected
- "Scans Terraform and Kubernetes files with seven rules and gives pass or fail" | src/posturegate/rules.py:249 | counted RULES

- "Apply all fixes" | src/posturegate/static/index.html:43 | the button label; pressed on the live address, the files changed

## Not run

- a model fix that arrived: on the live address the model took too long, so acceptance was exercised through check_proposal in tests
- the other Try it steps were run on the live address with a headless browser

## Pictures

- pending

## Unsure

- none
