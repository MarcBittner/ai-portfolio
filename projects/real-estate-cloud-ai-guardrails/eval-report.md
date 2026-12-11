# Eval report

Seeded problems: 7; decoys that must stay quiet: 6; resources in the estate: 20.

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
| net-exposure:security_group.bastion_ssh_temp | True | True | True | True | True |
| rds-exposure:rds_instance.analytics_db | True | True | True | True | True |
| iam-wildcard:iam_role.property_etl | True | True | True | True | True |
| tenant-scope:iam_role.app_property_reader | True | True | True | True | True |
| s3-resident-data:s3_bucket.property_exports | True | True | True | True | True |
| llm-resident-data:llm_app.insights_assistant | True | True | True | True | True |
| trail-coverage:cloudtrail.org_trail | True | True | True | True | True |

| Pipeline scenario | expected | got |
|---|---|---|
| clean | promoted | promoted |
| bad-module | blocked:policy-tests | blocked:policy-tests |
| provider-surprise | rolled_back:verify | rolled_back:verify |

Policy fixture suite: 20/20.
Gate: PASS
