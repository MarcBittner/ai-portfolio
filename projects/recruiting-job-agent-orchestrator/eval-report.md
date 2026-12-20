# Eval report

| rule | tp | fp | fn | precision | recall | f1 | pass |
|---|---|---|---|---|---|---|---|
| JA-PIPE-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | yes |
| JA-REPLY-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | yes |
| JA-WAIT-001 | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 | yes |

| sample | ticks to clean | clean | duplicate effects |
|---|---|---|---|
| thin-pipeline | 2 | yes | 0 |
| low-replies | 2 | yes | 0 |
| stalled-scheduling | 1 | yes | 0 |
| healthy | 0 | yes | 0 |
| edge-cases | 0 | yes | 0 |

Floors: F1 0.95; every sample search ends clean in at most 4 ticks with no duplicate effect.
