# Runbook: permission-aware retrieval connector

## Install
1. Mirror the image into your registry.
2. `terraform -chdir=terraform apply -var kubeconfig=... -var image_repository=...`
3. Run the acceptance check: `kubectl -n rag-connector exec deploy/rag-connector -- python -m ragconnector.evals`. It must print ACCEPTED.

## When something is wrong
| Symptom | Meaning | Action |
|---|---|---|
| "permission snapshot is N minutes old" | source sync has stopped | restore the sync; do not raise the limit to get answers back |
| "signature does not match" for real users | identity signing key changed | reload the key |
| a source is not indexed | its mapping failed validation | read the listed errors; fix the mapping, never widen the group list |
| a record is quarantined | it has no access list | ask the record's owner to set one |
| audit chain reports a break | an entry was edited or lost | preserve the log, treat as a security incident |

## Rollback
`helm -n rag-connector rollback rag-connector`. The index is rebuilt from sources on start, so there is no data to migrate.

## Before production
Replace the demo token signer with your identity provider (OIDC, RS256 keys from its JWKS endpoint), and ship the audit log to your SIEM.
