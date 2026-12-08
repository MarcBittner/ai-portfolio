# Eval (120 generated tenant mixes)

82 mixes already broke a p99 target on the current shared pool; the planner fixed 48 of them within budget.
65 mixes were feasible by quotas within budget (checked without the planner's search).

| strategy chosen | runs | degraded |
|---|---|---|
| degraded | 34 | 34 |
| keep the shared pool | 38 | 0 |
| per-tenant quotas | 16 | 0 |
| scale shared pool | 32 | 0 |

| metric | value | floor | gate |
|---|---|---|---|
| false_pass_rate | 0.002 | <= 0.02 | pass |
| feasible_solved_rate | 1.000 | >= 0.99 | pass |
| budget_respected_rate | 1.000 | >= 1.0 | pass |

False pass = the planner said a tenant is inside target, a 413-claim simulated run said it was not. Predicted p99 over simulated p99: median 1.3, minimum 0.56 (above 1 means the formula is conservative).
