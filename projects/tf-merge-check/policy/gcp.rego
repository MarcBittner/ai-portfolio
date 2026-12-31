# Input: `terraform show -json` of a plan for the google provider.
package gcp

import rego.v1

public_members := {"allUsers", "allAuthenticatedUsers"}

bucket_grants := {"google_storage_bucket_iam_member", "google_storage_bucket_iam_binding"}

project_grants := {"google_project_iam_member", "google_project_iam_binding"}

members(after) := {after.member} if after.member

members(after) := {m | some m in after.members} if after.members

applied contains rc if {
	some rc in input.resource_changes
	rc.change.actions != ["no-op"]
	rc.change.after
}

deny contains v if {
	some rc in applied
	rc.type in bucket_grants
	some m in members(rc.change.after)
	m in public_members
	v := {"rule": "public-bucket", "address": rc.address, "attribute": "member", "found": m}
}

deny contains v if {
	some rc in applied
	rc.type == "google_storage_bucket"
	rc.change.before.public_access_prevention == "enforced"
	rc.change.after.public_access_prevention != "enforced"
	v := {
		"rule": "public-guard-removed", "address": rc.address,
		"attribute": "public_access_prevention", "found": rc.change.after.public_access_prevention,
	}
}

deny contains v if {
	some rc in applied
	rc.type in project_grants
	rc.change.after.role in {"roles/owner", "roles/editor"}
	some m in members(rc.change.after)
	startswith(m, "user:")
	v := {"rule": "basic-role", "address": rc.address, "attribute": "role", "found": rc.change.after.role}
}

deny contains v if {
	some rc in input.resource_changes
	rc.type == "google_logging_project_sink"
	rc.change.actions == ["delete"]
	v := {"rule": "log-sink-removed", "address": rc.address, "attribute": "", "found": rc.change.before.name}
}

admin_ports := {22, 3389}

covers(spec, port) if to_number(spec) == port

covers(spec, port) if {
	parts := split(spec, "-")
	count(parts) == 2
	to_number(parts[0]) <= port
	port <= to_number(parts[1])
}

opens_admin_port(allow) if {
	allow.protocol in {"tcp", "6", "all"}
	object.get(allow, "ports", []) in [[], null]
}

opens_admin_port(allow) if {
	allow.protocol in {"tcp", "6"}
	some spec in allow.ports
	some port in admin_ports
	covers(spec, port)
}

deny contains v if {
	some rc in applied
	rc.type == "google_compute_firewall"
	object.get(rc.change.after, "direction", "INGRESS") != "EGRESS"
	object.get(rc.change.after, "disabled", false) != true
	some range in rc.change.after.source_ranges
	range in {"0.0.0.0/0", "::/0"}
	some allow in rc.change.after.allow
	opens_admin_port(allow)
	v := {"rule": "admin-port-open", "address": rc.address, "attribute": "source_ranges", "found": range}
}
