# Three promises, each with three answers: proven good, proven bad, not known.
package golive

results[s.id] := result(s) if some s in input.services

# One call can carry cases of different rules.
rule_of(s) := object.get(s, "rule", object.get(input, "rule", 0))

result(s) := {"verdict": "unknown", "none": false, "not_read": [], "findings": [unreadable]} if {
	not readable(s)
}

result(s) := {"verdict": verdict(found), "none": count(judged(s)) == 0, "not_read": not_read(s), "findings": found} if {
	readable(s)
	found := sort_findings(findings(s))
}

readable(s) if is_array(s.plan.resource_changes)

unreadable := {
	"state": "open", "order": 0, "address": "plan.json", "attribute": "", "value": "",
	"reason": "The plan file cannot be read, so nothing about this service is proven.",
	"way_out": "Make the plan again with terraform show -json.",
}

verdict(found) := "stopped" if {
	some f in found
	f.state == "bad"
} else := "unknown" if {
	count(found) > 0
} else := "fine"

# Bad before open, then by address, so the deciding line is the same on every run.
sort_findings(set) := [f | some x in sort([[rank[f.state], f.order, f.address, f] | some f in set]); f := x[3]]

rank := {"bad": 0, "open": 1}

findings(s) := files_aws(s) if {
	rule_of(s) == 1
	s.cloud == "aws"
}

findings(s) := files_google(s) if {
	rule_of(s) == 1
	s.cloud == "google"
}

findings(s) := databases_aws(s) if {
	rule_of(s) == 2
	s.cloud == "aws"
}

findings(s) := databases_google(s) if {
	rule_of(s) == 2
	s.cloud == "google"
}

findings(s) := release_aws(s) if {
	rule_of(s) == 3
	s.cloud == "aws"
}

findings(s) := release_google(s) if {
	rule_of(s) == 3
	s.cloud == "google"
}

# The resource kinds each rule judges. A service with none of them "has none".
judged_kinds := {
	1: {
		"aws_s3_bucket", "aws_s3_bucket_policy", "aws_s3_bucket_acl", "google_storage_bucket",
		"google_storage_bucket_iam_member", "google_storage_bucket_iam_binding", "google_storage_bucket_iam_policy",
	},
	2: {"aws_db_instance", "google_sql_database_instance"} | unread_databases,
	3: {"aws_iam_role", "google_iam_workload_identity_pool_provider", "google_service_account_iam_member", "google_service_account_iam_binding"},
}

judged(s) := [c | some c in changes(s); c.type in judged_kinds[rule_of(s)]] if rule_of(s) != 3

judged(s) := [c | some c in changes(s); trusts_outside(s, c)] if rule_of(s) == 3

# Kinds that could matter to a rule and that it does not read are named beside the row.
not_read(s) := sort({c.type | some c in changes(s); c.type in watched[rule_of(s)]})

watched := {
	1: {"aws_s3_access_point", "aws_s3control_multi_region_access_point", "aws_cloudfront_distribution", "google_compute_backend_bucket", "google_storage_managed_folder_iam_member"},
	2: unread_databases,
	3: {"aws_iam_user", "google_service_account_key", "aws_iam_access_key"},
}

unread_databases := {
	"aws_rds_cluster", "aws_dynamodb_table", "aws_docdb_cluster", "aws_neptune_cluster", "aws_redshift_cluster",
	"google_spanner_database", "google_bigtable_instance", "google_firestore_database", "google_redis_instance",
}
