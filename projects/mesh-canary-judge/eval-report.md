# Eval report

180 windows (30 seeds per cause). Labels come from how each window was generated, not from the judge.

| cause | expected | correct | promote | hold | rollback |
|---|---|---|---|---|---|
| clean | promote | 30/30 | 30 | 0 | 0 |
| cpu-bloat | hold | 30/30 | 0 | 30 | 0 |
| mtls-off | rollback | 30/30 | 0 | 0 | 30 |
| peak-surge | hold | 30/30 | 0 | 30 | 0 |
| thin-window | hold | 30/30 | 0 | 30 | 0 |
| bad-migration | rollback | 30/30 | 0 | 0 | 30 |

| metric | value | floor | gate |
|---|---|---|---|
| rollback_recall | 1.000 | >= 1.0 | pass |
| false_rollback_rate | 0.000 | <= 0.0 | pass |
| accuracy | 1.000 | >= 0.95 | pass |

Rollback detection using only the first minutes of the window:

| cause | detected | median minute | worst minute |
|---|---|---|---|
| mtls-off | 30/30 | 3 | 3 |
| bad-migration | 30/30 | 3 | 3 |
