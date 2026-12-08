# Eval report (offline, deterministic)

6 synthetic customers, each with a stored answer key of expected causes. Two have nothing wrong in their deployed configuration (or none deployed) and must give no action.

| cause | tp | fp | fn | precision | recall | f1 |
|---|---|---|---|---|---|---|
| SSO_CLAIM_MISMATCH | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| GROUP_UNMAPPED | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| K8S_PRINCIPAL_MISSING | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| TTL_OVER_POLICY | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| STANDING_PROD_ADMIN | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| MFA_OFF_PROD | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| WILDCARD_SCOPE | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| AGENT_MISSING | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| AGENT_UNREACHABLE | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| MACHINE_STATIC_CRED | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| **all** | 10 | 0 | 0 | 1.0 | 1.0 | 1.0 |

| customer | expected causes | found | match |
|---|---|---|---|
| harbor-payments | none | none | yes |
| meridian-retail | SSO_CLAIM_MISMATCH | SSO_CLAIM_MISMATCH | yes |
| atlas-health | none | none | yes |
| lumen-media | AGENT_MISSING, K8S_PRINCIPAL_MISSING, TTL_OVER_POLICY | AGENT_MISSING, K8S_PRINCIPAL_MISSING, TTL_OVER_POLICY | yes |
| nimbus-saas | AGENT_UNREACHABLE, GROUP_UNMAPPED, MACHINE_STATIC_CRED | AGENT_UNREACHABLE, GROUP_UNMAPPED, MACHINE_STATIC_CRED | yes |
| kestrel-logistics | MFA_OFF_PROD, STANDING_PROD_ADMIN, WILDCARD_SCOPE | MFA_OFF_PROD, STANDING_PROD_ADMIN, WILDCARD_SCOPE | yes |

| metric | value | floor |
|---|---|---|
| f1 | 1.0 | 1.0 |
| fix_verified | 1.0 | 1.0 |
| samples_explained | 1.0 | 1.0 |
| no_action | 1.0 | 1.0 |
| risk_sources | 1.0 | 1.0 |
| generated_replay | 1.0 | 1.0 |

Gate: **PASS**
