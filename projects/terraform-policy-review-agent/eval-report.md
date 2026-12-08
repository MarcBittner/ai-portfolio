# Eval report (offline, deterministic)

Three plans: `main` (5 seeded problems, 1 refactor), `clean` (0 problems, false-positive control), `holdout` (6 problems incl. deleted and unset resources).

| rule | tp | fp | fn | precision | recall | f1 |
|---|---|---|---|---|---|---|
| AWS-S3-001 | 2 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| AWS-IAM-001 | 2 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| AWS-NET-001 | 3 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| AZ-STG-001 | 2 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| AWS-RDS-001 | 2 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| **all** | 11 | 0 | 0 | 1.0 | 1.0 | 1.0 |

| metric | value | floor |
|---|---|---|
| f1 | 1.0 | 0.95 |
| fix_verified | 1.0 | 1.0 |
| gating | 1.0 | 1.0 |
| refactor | 1.0 | 1.0 |

Gate: **PASS**
