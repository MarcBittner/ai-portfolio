# Claims checked
- "Code decides what can be approved." | src/maccess/api.py:90 | live demo: risky change then Approve was refused with reasons; rule proposal then Approve gave the config
- "Common shortcuts are blocked." | src/maccess/domain.py:153 | live demo risky change failed four guard rules; {"redaction":"off"} on a public request passed, quota_rpm -5 passed
- "The model gets one retry." | src/maccess/kit.py:65 | read the loop; ran tests/test_app.py blocked-model case (2 tries); primary as a list raised TypeError
- "The demo runs without a model." | src/maccess/domain.py:174 | python -m maccess.evaluate: rule planner 4/4; live demo used it when the gateway did not answer
- "You see five findings, among them a provider with no signed agreement for patient data." | src/maccess/domain.py:91 | live demo Analyze: 5 blocking findings
- "Quota may not exceed 600 requests per minute." | src/maccess/domain.py:20 | literal
- "up to 200 proposals and 50 audit entries" | src/maccess/api.py:37 | literal
- "Monthly cost, taken on the dearer of the two providers and rounded to the cent, must fit the budget." | src/maccess/domain.py:96 | evaluation case over budget on the failover path: flagged

## Not run
- Run it: pytest and the evaluation run with PYTHONPATH=src in a shared venv, not with pip install -e.

## Pictures
- Pending, added by script.

## Unsure
- None.
