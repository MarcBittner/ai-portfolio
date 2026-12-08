# Eval report

8 hand-labelled briefs; harness run live against the built-in endpoint.

- Scalar field accuracy: 98.6% (gate 95%)
- Feature precision: 100.0% (gate 90%)
- Feature recall: 100.0% (gate 90%)
- Harness outcomes matching expectation: 17/17
- Gate: PASS

## Extraction misses

- retention_days: expected 0, got 7 (A 2 PB archive of video footage, 25 MB each, 7-day retention...)

## Harness

| sample | criterion | expected | got |
|---|---|---|---|
| ai | integrity | pass | pass |
| ai | listing | pass | pass |
| ai | delete | pass | pass |
| ai | multipart | pass | pass |
| ai | ranged_get | pass | pass |
| ai | versioning | fail | fail |
| backup | integrity | pass | pass |
| backup | listing | pass | pass |
| backup | delete | pass | pass |
| backup | object_lock | fail | fail |
| backup | lifecycle | fail | fail |
| backup | kms_encryption | fail | fail |
| media | integrity | pass | pass |
| media | listing | pass | pass |
| media | delete | pass | pass |
| media | presigned_urls | pass | pass |
| media | ranged_get | pass | pass |
