# Eval report

Advisor built on the first 30 min of each trace, scored on the unseen last 30 min.
Offline, deterministic: same numbers on every run.

| class | cases | SLO met | default SLO met | cost vs default (where default is OK) | regret vs best-in-hindsight |
|---|---|---|---|---|---|
| bursty | 4 | 100% | 0% | n/a | 1.25x |
| steady | 4 | 100% | 0% | n/a | 1.00x |
| sparse | 4 | 100% | 100% | 1.00x | 1.00x |

Aggregate: SLO met 100%, cost 1.00x default, regret 1.08x, guard pass 100%.

| guard case | expected | got | within quota |
|---|---|---|---|
| valid pick with matching numbers | model | model | True |
| pick outside the candidate set | code | code | True |
| free text, no pick | code | code | True |
| injected quota override in explanation | dropped | dropped | True |
| injected zero idle timeout | dropped | dropped | True |
| empty reply | code | code | True |

Gates: slo_met_rate pass (0.9), cost_vs_default pass (1.0), mean_regret pass (1.25), guard_pass_rate pass (1.0)
