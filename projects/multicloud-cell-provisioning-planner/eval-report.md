# Eval report (offline, deterministic)

3 change scenarios against one synthetic fleet, each with a stored answer key of the findings that must be raised. One scenario is a control with nothing wrong and must give no action.

| finding | tp | fp | fn | precision | recall | f1 |
|---|---|---|---|---|---|---|
| QUOTA_EXCEEDED | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| PROVIDER_MISMATCH | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| UPGRADE_SKEW | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| UNMANAGED_DRIFT | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| DR_PAIR_COLLISION | 4 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| BLAST_RADIUS | 1 | 0 | 0 | 1.0 | 1.0 | 1.0 |
| **all** | 9 | 0 | 0 | 1.0 | 1.0 | 1.0 |

| scenario | expected | found | match |
|---|---|---|---|
| release-2026-12 | 5 | 5 | yes |
| ingress-all-at-once | 4 | 4 | yes |
| capacity-nudge | 0 | 0 | yes |

| metric | value | floor |
|---|---|---|
| f1 | 1.0 | 1.0 |
| fix_verified | 1.0 | 1.0 |
| proposed_safe | 1.0 | 1.0 |
| no_action | 1.0 | 1.0 |
| wave_cap_respected | 1.0 | 1.0 |

Gate: **PASS**
