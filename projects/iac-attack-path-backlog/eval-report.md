# Regression report

Offline, no model. Labelled synthetic samples.

| case | expected | got | result |
|---|---|---|---|
| check admin-port | 1 | 1 | pass |
| check db-unencrypted | 1 | 1 | pass |
| check imdsv1 | 1 | 1 | pass |
| check no-kms-rotation | 1 | 1 | pass |
| check open-db-port | 1 | 1 | pass |
| check open-url | 1 | 1 | pass |
| check plain-secret | 1 | 1 | pass |
| check public-bucket | 1 | 1 | pass |
| check public-db | 1 | 1 | pass |
| check trail | 1 | 1 | pass |
| check wildcard-iam | 1 | 1 | pass |
| sensitive stores reached (exposed repo) | 5 | 5 | pass |
| attack paths (hardened repo, negative control) | 0 | 0 | pass |
| findings (hardened repo, negative control) | 0 | 0 | pass |
| report triage: ssrf | imdsv1 | imdsv1 | pass |
| report triage: assistant | open-url | open-url | pass |
| report triage: uploads | public-bucket | public-bucket | pass |
| report triage: injected | admin-port | admin-port | pass |
| report triage: database | public-db | public-db | pass |
| report triage: password | plain-secret | plain-secret | pass |
| report triage: clickjack | no match | no match | pass |

**21/21 passed.**
