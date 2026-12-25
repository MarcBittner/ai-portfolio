# Claims

- "Code decides the verdicts." | src/rollout_kit/scan.py:145 | Scan on the live demo and pytest; verdict comes from rule actions, no model call in scan
- "A drafted rule must fit a fixed shape." | src/rollout_kit/scan.py:103 | pytest test_bad_rule_is_422 and test_rule_validation_rejects_unknown_field_op_and_types
- "Explanations get a narrow check." | src/rollout_kit/explain.py:25 | Why? on the live demo returned a small-model sentence with a wrong statement in words, so only digits and addresses are claimed
- "The score can show a miss." | src/rollout_kit/tune.py:54 | Tune alerts on the live demo: missed web-dashboard/tinyid
- "With the built-in rules, one such package gets no page or ticket." | src/rollout_kit/truth.py:5 | Tune alerts on the live demo

## Not run

Nothing.

## Pictures

Pending: a script adds them.

## Unsure

Nothing.
