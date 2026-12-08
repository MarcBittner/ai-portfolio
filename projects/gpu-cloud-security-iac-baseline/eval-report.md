# Eval report

Seeded problems: 5; decoys that must stay quiet: 4; resources in the campus: 25.

| Check | Value | Floor |
|---|---|---|
| precision | 1.00 | 1.0 |
| recall | 1.00 | 1.0 |
| decoys_flagged | 0 | 0 |
| origin | 1.00 | 1.0 |
| recommended | 1.00 | 1.0 |
| blocked_set | 1.00 | 1.0 |
| fix_clears_without_new_findings | 1.00 | 1.0 |
| approval_gate | 1.00 | 1.0 |
| pipeline | 1.00 | 1.0 |
| policy_tests | 1.00 | 1.0 |
| end_to_end_findings_left | 0 | 0 |

| Finding | origin | recommended | blocked set | clears, adds nothing | approval gate |
|---|---|---|---|---|---|
| net-bmc-exposure:firewall_rule.allow_bmc_from_tenants | True | True | True | True | True |
| net-tenant-isolation:route_table.tenant_b | True | True | True | True | True |
| weights-protection:object_bucket.weights_tenant_b | True | True | True | True | True |
| win-patch-age:windows_ring.prod | True | True | True | True | True |
| obs-security-alerts:prometheus_rule.security_pack | True | True | True | True | True |

| Pipeline scenario | expected | got |
|---|---|---|
| clean | promoted | promoted |
| bad-module | blocked:policy-tests | blocked:policy-tests |
| provider-surprise | rolled_back:verify | rolled_back:verify |

Policy fixture suite: 14/14.
Gate: PASS
