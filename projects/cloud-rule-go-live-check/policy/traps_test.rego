package golive_test

import data.golive

repo := {"owner": "org", "name": "app", "owner_id": "11", "repo_id": "22"}

open_account := {"block_public_acls": false, "ignore_public_acls": false, "block_public_policy": false, "restrict_public_buckets": false}

closed_account := {"block_public_acls": true, "ignore_public_acls": true, "block_public_policy": true, "restrict_public_buckets": true}

rc(address, type, after, unknown) := {
	"address": address, "type": type, "mode": "managed", "name": "x",
	"change": {"actions": ["create"], "after": after, "after_unknown": unknown},
}

verdict(rule, cloud, account, changes) := v if {
	v := golive.results.s.verdict with input as {
		"rule": rule,
		"services": [{
			"id": "s", "cloud": cloud, "holds": "the files", "repo": repo, "account": account,
			"plan": {"resource_changes": changes, "configuration": {"root_module": {}}},
		}],
	}
}

bucket := rc("aws_s3_bucket.b", "aws_s3_bucket", {"bucket": "n"}, {})

pab(v) := rc("aws_s3_bucket_public_access_block.b", "aws_s3_bucket_public_access_block", {
	"bucket": "n", "block_public_acls": v, "ignore_public_acls": v, "block_public_policy": v, "restrict_public_buckets": v,
}, {})

statement(principal, condition) := object.union({"Effect": "Allow", "Principal": principal, "Action": "s3:GetObject", "Resource": "arn:aws:s3:::n/*"}, condition)

policy(statements) := rc("aws_s3_bucket_policy.b", "aws_s3_bucket_policy", {"bucket": "n", "policy": json.marshal({"Version": "2012-10-17", "Statement": statements})}, {})

unknown_policy := rc("aws_s3_bucket_policy.b", "aws_s3_bucket_policy", {"bucket": "n"}, {"policy": true})

test_public_policy_but_account_blocks if verdict(1, "aws", closed_account, [bucket, pab(false), policy([statement("*", {})])]) == "fine"

test_public_policy_nothing_blocks if verdict(1, "aws", open_account, [bucket, pab(false), policy([statement("*", {})])]) == "stopped"

test_unknown_policy_bucket_blocked if verdict(1, "aws", open_account, [bucket, pab(true), unknown_policy]) == "fine"

test_unknown_policy_nothing_blocks if verdict(1, "aws", open_account, [bucket, pab(false), unknown_policy]) == "unknown"

test_new_bucket_without_block_is_blocked_by_default if verdict(1, "aws", open_account, [bucket, policy([statement("*", {})])]) == "fine"

test_two_statements_one_public if {
	org := statement("*", {"Condition": {"StringEquals": {"aws:PrincipalOrgID": "o-1"}}})
	verdict(1, "aws", open_account, [bucket, pab(false), policy([org, statement({"AWS": "*"}, {})])]) == "stopped"
}

test_fixed_organization_is_not_public if {
	org := statement("*", {"Condition": {"StringEquals": {"aws:PrincipalOrgID": "o-1"}}})
	verdict(1, "aws", open_account, [bucket, pab(false), policy([org])]) == "fine"
}

test_half_the_internet_is_public if {
	wide := statement("*", {"Condition": {"IpAddress": {"aws:SourceIp": "0.0.0.0/1"}}})
	verdict(1, "aws", open_account, [bucket, pab(false), policy([wide])]) == "stopped"
}

test_narrow_range_is_fixed if {
	narrow := statement("*", {"Condition": {"IpAddress": {"aws:SourceIp": "203.0.113.0/24"}}})
	verdict(1, "aws", open_account, [bucket, pab(false), policy([narrow])]) == "fine"
}

test_wildcard_vpc_is_public if {
	vpc := statement("*", {"Condition": {"StringLike": {"aws:SourceVpc": "vpc-*"}}})
	verdict(1, "aws", open_account, [bucket, pab(false), policy([vpc])]) == "stopped"
}

test_missing_account_record_and_open_bucket if verdict(1, "aws", null, [bucket, pab(false), policy([statement("*", {})])]) == "unknown"

gbucket(pap) := rc("google_storage_bucket.b", "google_storage_bucket", {"name": "n", "public_access_prevention": pap}, {})

gmember(m) := rc("google_storage_bucket_iam_member.r", "google_storage_bucket_iam_member", {"bucket": "n", "role": "roles/storage.objectViewer", "member": m}, {})

not_enforced := {"public_access_prevention_enforced": false}

test_all_authenticated_users if verdict(1, "google", not_enforced, [gbucket("inherited"), gmember("allAuthenticatedUsers")]) == "stopped"

test_organization_enforces if verdict(1, "google", {"public_access_prevention_enforced": true}, [gbucket("inherited"), gmember("allUsers")]) == "fine"

test_bucket_enforces if verdict(1, "google", null, [gbucket("enforced"), gmember("allUsers")]) == "fine"

test_record_missing_and_public_grant if verdict(1, "google", null, [gbucket("inherited"), gmember("allUsers")]) == "unknown"

test_member_unknown if {
	m := rc("google_storage_bucket_iam_member.r", "google_storage_bucket_iam_member", {"bucket": "n"}, {"member": true})
	verdict(1, "google", not_enforced, [gbucket("inherited"), m]) == "unknown"
}

test_prevention_unset_and_public_grant if {
	b := rc("google_storage_bucket.b", "google_storage_bucket", {"name": "n"}, {"public_access_prevention": true})
	verdict(1, "google", not_enforced, [b, gmember("allUsers")]) == "unknown"
}

test_deleted_resource_is_ignored if {
	gone := object.union(gmember("allUsers"), {"change": {"actions": ["delete"], "after": null}})
	verdict(1, "google", not_enforced, [gbucket("inherited"), gone]) == "fine"
}

test_no_bucket_has_none if {
	verdict(1, "aws", open_account, []) == "fine"
}

db(extra, unknown) := rc("aws_db_instance.d", "aws_db_instance", object.union({"delete_automated_backups": true, "deletion_protection": false}, extra), unknown)

test_kept_but_backups_die if verdict(2, "aws", open_account, [db({"backup_retention_period": 7}, {})]) == "stopped"

test_kept_and_protected if verdict(2, "aws", open_account, [db({"backup_retention_period": 7, "deletion_protection": true}, {})]) == "fine"

test_kept_and_backups_outlive if verdict(2, "aws", open_account, [db({"backup_retention_period": 7, "delete_automated_backups": false}, {})]) == "fine"

test_retention_unset if verdict(2, "aws", open_account, [db({"deletion_protection": true}, {"backup_retention_period": true})]) == "unknown"

test_retention_unset_but_deletion_already_bad if verdict(2, "aws", open_account, [db({}, {"backup_retention_period": true})]) == "stopped"

test_other_database_kind_is_not_judged_fine if verdict(2, "aws", open_account, [rc("aws_rds_cluster.c", "aws_rds_cluster", {}, {})]) == "unknown"

sql(version, backup, settings, top) := rc("google_sql_database_instance.d", "google_sql_database_instance", object.union({
	"database_version": version,
	"settings": [object.union({"backup_configuration": [backup]}, settings)],
}, top), {})

pg := {"enabled": true, "point_in_time_recovery_enabled": true, "transaction_log_retention_days": 7}

guarded := {"deletion_protection_enabled": true}

test_postgres_good if verdict(2, "google", not_enforced, [sql("POSTGRES_16", pg, guarded, {})]) == "fine"

test_mysql_with_postgres_setting if verdict(2, "google", not_enforced, [sql("MYSQL_8_0", pg, guarded, {})]) == "stopped"

test_terraform_only_protection if verdict(2, "google", not_enforced, [sql("POSTGRES_16", pg, {}, {"deletion_protection": true})]) == "stopped"

test_log_days_unset if {
	s := sql("POSTGRES_16", object.remove(pg, ["transaction_log_retention_days"]), guarded, {})
	open := object.union(s, {"change": {"after_unknown": {"settings": [{"backup_configuration": [{"transaction_log_retention_days": true}]}]}}})
	verdict(2, "google", not_enforced, [open]) == "unknown"
}

github_arn := "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"

role(operator, sub) := rc("aws_iam_role.r", "aws_iam_role", {"name": "r", "assume_role_policy": json.marshal({"Statement": [{
	"Effect": "Allow", "Principal": {"Federated": github_arn}, "Action": "sts:AssumeRoleWithWebIdentity",
	"Condition": {operator: {"token.actions.githubusercontent.com:sub": sub}},
}]})}, {})

test_own_repository if verdict(3, "aws", open_account, [role("StringLike", "repo:org/app:*")]) == "fine"

test_own_repository_with_ids if verdict(3, "aws", open_account, [role("StringEquals", "repo:org@11/app@22:ref:refs/heads/main")]) == "fine"

test_another_repository if verdict(3, "aws", open_account, [role("StringLike", "repo:org/other:*")]) == "stopped"

test_whole_organization if verdict(3, "aws", open_account, [role("StringLike", "repo:org/*")]) == "stopped"

test_repository_name_wildcard if verdict(3, "aws", open_account, [role("StringLike", "repo:org/app*")]) == "stopped"

test_trust_policy_unknown if verdict(3, "aws", open_account, [rc("aws_iam_role.r", "aws_iam_role", {"name": "r"}, {"assume_role_policy": true})]) == "unknown"

provider(condition) := rc("google_iam_workload_identity_pool_provider.g", "google_iam_workload_identity_pool_provider", {
	"workload_identity_pool_id": "ci", "attribute_condition": condition,
	"attribute_mapping": {"google.subject": "assertion.sub", "attribute.repository": "assertion.repository", "attribute.repository_id": "assertion.repository_id"},
	"oidc": [{"issuer_uri": "https://token.actions.githubusercontent.com"}],
}, {})

pool := "principalSet://iam.googleapis.com/projects/1/locations/global/workloadIdentityPools/ci"

act_as(member) := rc("google_service_account_iam_member.a", "google_service_account_iam_member", {"role": "roles/iam.workloadIdentityUser", "member": member}, {})

owner_only := "assertion.repository_owner_id == '11'"

test_organization_condition_open_binding if verdict(3, "google", not_enforced, [provider(owner_only), act_as(concat("", [pool, "/*"]))]) == "stopped"

test_binding_names_own_repository if verdict(3, "google", not_enforced, [provider(owner_only), act_as(concat("", [pool, "/attribute.repository_id/22"]))]) == "fine"

test_condition_names_own_repository if verdict(3, "google", not_enforced, [provider("assertion.repository_id == '22'"), act_as(concat("", [pool, "/*"]))]) == "fine"

test_binding_names_another if verdict(3, "google", not_enforced, [provider(owner_only), act_as(concat("", [pool, "/attribute.repository_id/99"]))]) == "stopped"

test_no_condition_open_binding if verdict(3, "google", not_enforced, [provider(null), act_as(concat("", [pool, "/*"]))]) == "stopped"

test_condition_with_or_is_not_guessed if verdict(3, "google", not_enforced, [provider("assertion.repository_id == '22' || assertion.actor == 'x'"), act_as(concat("", [pool, "/*"]))]) == "unknown"

member_unknown := rc("google_service_account_iam_member.a", "google_service_account_iam_member", {"role": "roles/iam.workloadIdentityUser"}, {"member": true})

test_who_may_act_is_unknown if verdict(3, "google", not_enforced, [provider(owner_only), member_unknown]) == "unknown"

test_unknown_member_but_condition_pins if verdict(3, "google", not_enforced, [provider("assertion.repository_id == '22'"), member_unknown]) == "fine"
