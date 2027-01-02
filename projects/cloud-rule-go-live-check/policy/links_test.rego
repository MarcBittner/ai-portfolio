package golive_test

import data.golive

full(rule, cloud, account, changes, configuration) := r if {
	r := golive.results.s with input as {
		"rule": rule,
		"services": [{
			"id": "s", "cloud": cloud, "holds": "the files", "repo": repo, "account": account,
			"plan": {"resource_changes": changes, "configuration": {"root_module": configuration}},
		}],
	}
}

refers(ref) := {"references": [ref]}

in_module := {"address": "module.a.module.b.aws_s3_bucket.b", "type": "aws_s3_bucket", "mode": "managed", "change": {"actions": ["create"], "after": {"bucket": "n"}, "after_unknown": {}}}

deep_policy := {"address": "module.a.module.b.aws_s3_bucket_policy.p", "type": "aws_s3_bucket_policy", "mode": "managed", "change": {"actions": ["create"], "after": {"policy": json.marshal({"Statement": [statement("*", {})]})}, "after_unknown": {"bucket": true}}}

deep_open := object.union(pab(false), {"address": "module.a.module.b.aws_s3_bucket_public_access_block.x", "change": {"after_unknown": {"bucket": true}}})

deep_module := {"resources": [
	{"address": "aws_s3_bucket.b", "expressions": {}},
	{"address": "aws_s3_bucket_policy.p", "expressions": {"bucket": refers("aws_s3_bucket.b.id")}},
	{"address": "aws_s3_bucket_public_access_block.x", "expressions": {"bucket": refers("aws_s3_bucket.b.id")}},
]}

two_deep := {"module_calls": {"a": {"module": {"module_calls": {"b": {"module": deep_module}}}}}}

test_module_two_levels_deep if {
	r := full(1, "aws", open_account, [in_module, deep_policy, object.remove(deep_open, [])], two_deep)
	r.verdict == "stopped"
	r.findings[0].address == "module.a.module.b.aws_s3_bucket_policy.p"
}

numbered(i, pap) := rc(sprintf("google_storage_bucket.b[%d]", [i]), "google_storage_bucket", {"public_access_prevention": pap}, {"name": true})

numbered_member(i, m) := object.union(
	rc(sprintf("google_storage_bucket_iam_member.r[%d]", [i]), "google_storage_bucket_iam_member", {"role": "roles/storage.objectViewer", "member": m}, {"bucket": true}),
	{"index": i},
)

counted := {"resources": [
	{"address": "google_storage_bucket.b", "expressions": {}},
	{"address": "google_storage_bucket_iam_member.r", "expressions": {"bucket": {"references": ["google_storage_bucket.b", "count.index"]}}},
]}

test_count_matches_each_grant_to_its_own_bucket if {
	buckets := [object.union(numbered(0, "enforced"), {"index": 0}), object.union(numbered(1, "inherited"), {"index": 1})]
	members := [numbered_member(0, "allUsers"), numbered_member(1, "allUsers")]
	r := full(1, "google", not_enforced, array.concat(buckets, members), counted)
	count(r.findings) == 1
	r.findings[0].address == "google_storage_bucket_iam_member.r[1]"
}

looped := {"resources": [
	{"address": "google_storage_bucket.b", "expressions": {}},
	{
		"address": "google_storage_bucket_iam_member.r", "for_each_expression": {"references": ["google_storage_bucket.b"]},
		"expressions": {"bucket": {"references": ["each.value.name", "each.value"]}},
	},
]}

test_for_each_over_buckets if {
	bucket_x := object.union(numbered(0, "enforced"), {"address": "google_storage_bucket.b[\"x\"]", "index": "x"})
	member_x := object.union(numbered_member(0, "allUsers"), {"address": "google_storage_bucket_iam_member.r[\"x\"]", "index": "x"})
	full(1, "google", not_enforced, [bucket_x, member_x], looped).verdict == "fine"
}

test_public_acl if {
	acl := rc("aws_s3_bucket_acl.b", "aws_s3_bucket_acl", {"bucket": "n", "acl": "public-read"}, {})
	configured_acl := {"resources": [{"address": "aws_s3_bucket_acl.b", "expressions": {"acl": {"constant_value": "public-read"}}}]}
	full(1, "aws", open_account, [bucket, pab(false), acl], configured_acl).verdict == "stopped"
	full(1, "aws", closed_account, [bucket, pab(false), acl], configured_acl).verdict == "fine"
}

test_no_backups_at_all if {
	verdict(2, "google", not_enforced, [sql("POSTGRES_16", {"enabled": false}, guarded, {})]) == "stopped"
}

test_one_day_of_logs if {
	few := object.union(pg, {"transaction_log_retention_days": 1})
	verdict(2, "google", not_enforced, [sql("POSTGRES_16", few, guarded, {})]) == "stopped"
}

test_binding_to_a_pool_outside_the_plan if {
	verdict(3, "google", not_enforced, [act_as(concat("", [pool, "/*"]))]) == "unknown"
}

test_release_role_that_also_lets_an_account_in if {
	trust := {"Statement": [
		{"Effect": "Allow", "Principal": {"Federated": github_arn}, "Condition": {"StringLike": {"token.actions.githubusercontent.com:sub": "repo:org/app:*"}}},
		{"Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::111122223333:root"}},
	]}
	r := rc("aws_iam_role.r", "aws_iam_role", {"assume_role_policy": json.marshal(trust)}, {})
	verdict(3, "aws", open_account, [r]) == "unknown"
}
