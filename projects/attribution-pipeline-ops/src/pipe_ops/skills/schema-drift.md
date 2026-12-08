---
id: schema-drift
title: Upstream schema change
cause: schema_drift
dimension: schema_version
action: schema_mapping
ratio_min: 3.0
explain_min: 0.5
---
## Symptoms
Normalize failures begin with no deploy on our side and carry a new schema version from one source, usually a store platform. Parse errors land in the dead-letter queue and its depth grows.

## Mitigation
Add a field mapping for the new version beside the old one, then replay the dead-lettered batches. Mapping changes affect production data: propose the change as a pull request and wait for approval. Do not drop the failing batches.

## Verify
Normalize failures return to baseline, the dead-letter queue drains and the replayed batches appear in attribution.
