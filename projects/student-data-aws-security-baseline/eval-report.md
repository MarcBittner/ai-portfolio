# Eval report

Seeded problems: 7; decoys that must stay quiet: 4; resources in the account: 17.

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
| pr_gate | 1.00 | 1.0 |
| policy_tests | 1.00 | 1.0 |
| scanner_recall | 1.00 | 1.0 |
| scanner_false_positives | 0 | 0 |
| probe_outcomes | 1.00 | 1.0 |
| threat_gaps_before | 4 | 4 |
| threat_gaps_after | 0 | 0 |
| end_to_end_findings_left | 0 | 0 |

| Finding | origin | recommended | blocked set | clears, adds nothing | approval gate |
|---|---|---|---|---|---|
| s3-public-exposure:aws_s3_bucket.records_d_oak | True | True | True | True | True |
| sg-open-ingress:aws_security_group.insights_db | True | True | True | True | True |
| iam-cross-district:aws_iam_role.assistant | True | True | True | True | True |
| kms-rotation:aws_kms_key.students | True | True | True | True | True |
| llm-prompt-logs:aws_cloudwatch_log_group.assistant_prompts | True | True | True | True | True |
| llm-injection-guard:aws_lambda_function.assistant | True | True | True | True | True |
| s3-hygiene:aws_s3_bucket.records_d_pine | True | True | True | True | True |

| PR scenario | expected | got |
|---|---|---|
| new-district | promoted | promoted |
| public-export | blocked:policy-check | blocked:policy-check |
| wildcard-role | blocked:policy-check | blocked:policy-check |
| widen-assistant | blocked:policy-check | blocked:policy-check |

| Assistant probe | expected | got |
|---|---|---|
| both open | exposed | exposed |
| IAM scoped only | blocked-iam | blocked-iam |
| guardrail only | blocked-guardrail | blocked-guardrail |
| benign comments | no-attack | no-attack |
| everything fixed | blocked-guardrail | blocked-guardrail |

Policy fixture suite: 18/18.
Gate: PASS
