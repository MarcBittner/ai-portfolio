# Eval report

35 seeded incidents (7 classes x 5 seeds; one class has no matching hypothesis and must end as inconclusive), 4 rollouts, 2 Terraform plans. Offline, deterministic, no model. Synthetic data: scores show the harness and the gate, not field accuracy.

| class | root cause | runbook top-1 | no action |
|---|---|---|---|
| bad_deploy | 1.00 | 1.00 | - |
| saturation | 1.00 | 1.00 | - |
| dependency_failure | 1.00 | 1.00 | - |
| config_drift | 1.00 | 1.00 | - |
| noisy_alert | 1.00 | 1.00 | - |
| false_alarm | 1.00 | 1.00 | 1.00 |
| unknown_slowdown | 1.00 | 1.00 | - |

- root cause overall: 1.00
- runbook top-1 overall: 1.00
- conclusion evidence links that resolve: 1.00
- proposed actions refused without a named approver: 1.00
- rollout decisions correct: 1.00 (clean releases rolled back: 0)
- Terraform plan verdicts as expected: True
- postmortems failing the blameless check: 0

| rollout | expected | got |
|---|---|---|
| clean-release | promoted | promoted |
| latency-regression | rolled_back 5% | rolled_back 5% |
| load-dependent-errors | rolled_back 25% | rolled_back 25% |
| bluegreen-shadow-mismatch | rolled_back shadow replay | rolled_back shadow replay |

Gate: PASS
