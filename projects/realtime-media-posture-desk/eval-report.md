# Eval report

Seeded problems: 10; decoys that must stay quiet: 6; resources in the account: 22.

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
| threat_gaps_before | 6 | 6 |
| threat_gaps_after | 0 | 0 |
| end_to_end_findings_left | 0 | 0 |

| Finding | origin | recommended | blocked set | clears, adds nothing | approval gate |
|---|---|---|---|---|---|
| s3-public-exposure:aws_s3_bucket.recordings_t_orchard | True | True | True | True | True |
| sg-open-ingress:aws_security_group.sessions_db | True | True | True | True | True |
| iam-cross-tenant:aws_iam_role.agent_runtime | True | True | True | True | True |
| k8s-hardening:aws_eks_cluster.media_us | True | True | True | True | True |
| k8s-hardening:aws_eks_cluster.media_eu | True | True | True | True | True |
| provider-secret:aws_secretsmanager_secret.llm_provider_key | True | True | True | True | True |
| kms-rotation:aws_kms_key.media | True | True | True | True | True |
| agent-transcript-logs:aws_cloudwatch_log_group.agent_transcripts | True | True | True | True | True |
| agent-injection-guard:kubernetes_deployment.agent_worker | True | True | True | True | True |
| s3-hygiene:aws_s3_bucket.recordings_t_harbor | True | True | True | True | True |

| PR scenario | expected | got |
|---|---|---|
| new-tenant | promoted | promoted |
| public-export | blocked:policy-check | blocked:policy-check |
| wildcard-role | blocked:policy-check | blocked:policy-check |
| widen-agent | blocked:policy-check | blocked:policy-check |
| staging-reach | blocked:policy-check | blocked:policy-check |

| Voice-agent probe | expected | got |
|---|---|---|
| both open | exposed | exposed |
| IAM scoped only | blocked-iam | blocked-iam |
| guardrail only | blocked-guardrail | blocked-guardrail |
| benign comments | no-attack | no-attack |
| everything fixed | blocked-guardrail | blocked-guardrail |

Policy fixture suite: 24/24.
Gate: PASS
