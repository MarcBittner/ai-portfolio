package gate

import rego.v1

# input: {resources: [{address, type, values}], new_paths: [...], unknown: [...], exceptions: [...]}

finding(rule, severity, resource, message, controls) := {
	"rule": rule,
	"severity": severity,
	"resource": resource,
	"message": message,
	"controls": controls,
}

as_array(x) := x if is_array(x)

as_array(x) := [x] if not is_array(x)

statements(r, field) := as_array(json.unmarshal(r.values[field]).Statement)

findings contains finding("BR-01", "critical", p.entry_id, sprintf("%s can now reach %s", [p.entry, p.jewel]), ["CC6.1", "CC6.3"]) if {
	some p in input.new_paths
}

findings contains finding("IAM-01", "high", r.address, sprintf("allows %s on every resource", [a]), ["CC6.1", "CC6.3"]) if {
	some r in input.resources
	r.type in {"aws_iam_role_policy", "aws_iam_policy"}
	some s in statements(r, "policy")
	s.Effect == "Allow"
	"*" in as_array(s.Resource)
	some a in as_array(s.Action)
	endswith(a, "*")
}

trust_pinned(s) if {
	some op, conds in s.Condition
	startswith(op, "String")
	some key, val in conds
	endswith(key, ":sub")
	every v in as_array(val) {
		not contains(v, "*")
	}
}

findings contains finding("IAM-02", "critical", r.address, "trust policy accepts any identity from its provider: no exact :sub condition", ["CC6.1", "CC6.6"]) if {
	some r in input.resources
	r.type == "aws_iam_role"
	some s in statements(r, "assume_role_policy")
	s.Effect == "Allow"
	s.Principal.Federated
	not trust_pinned(s)
}

escalation_actions := {"iam:*", "*", "iam:putrolepolicy", "iam:attachrolepolicy", "iam:updateassumerolepolicy", "iam:createpolicyversion"}

findings contains finding("IAM-03", "high", r.address, sprintf("%s on %s lets the holder rewrite permissions, including its own", [a, res]), ["CC6.3", "CC8.1"]) if {
	some r in input.resources
	r.type in {"aws_iam_role_policy", "aws_iam_policy"}
	some s in statements(r, "policy")
	s.Effect == "Allow"
	some res in as_array(s.Resource)
	res in {"*", "arn:aws:iam::111111111111:role/*"}
	some a in as_array(s.Action)
	lower(a) in escalation_actions
}

findings contains finding("IAM-04", "high", r.address, "creates a long-lived key; use workload identity", ["CC6.1"]) if {
	some r in input.resources
	r.type in {"aws_iam_access_key", "google_service_account_key"}
}

broad_gcp_roles := {"roles/owner", "roles/editor", "roles/iam.serviceAccountTokenCreator", "roles/iam.serviceAccountKeyAdmin"}

findings contains finding("IAM-05", "high", r.address, sprintf("grants %s on the whole project", [r.values.role]), ["CC6.1", "CC6.3"]) if {
	some r in input.resources
	r.type in {"google_project_iam_member", "google_project_iam_binding"}
	r.values.role in broad_gcp_roles
}

findings contains finding("NET-01", "high", r.address, "cluster API endpoint is open to the whole internet", ["CC6.6"]) if {
	some r in input.resources
	r.type == "aws_eks_cluster"
	some v in r.values.vpc_config
	v.endpoint_public_access
	"0.0.0.0/0" in v.public_access_cidrs
}

admin_ports := {22, 3389, 6443, 10250}

findings contains finding("NET-02", "high", r.address, sprintf("port %d is open to the whole internet", [port]), ["CC6.6"]) if {
	some r in input.resources
	r.type == "aws_security_group"
	some rule in r.values.ingress
	"0.0.0.0/0" in rule.cidr_blocks
	some port in admin_ports
	rule.from_port <= port
	rule.to_port >= port
}

findings contains finding("LOG-01", "medium", r.address, "cluster audit log is switched off", ["CC7.2"]) if {
	some r in input.resources
	r.type == "aws_eks_cluster"
	not "audit" in {t | some t in r.values.enabled_cluster_log_types}
}

findings contains finding("ENC-01", "medium", r.address, "cluster secrets are not envelope encrypted", ["CC6.1"]) if {
	some r in input.resources
	r.type == "aws_eks_cluster"
	count(object.get(r.values, "encryption_config", [])) == 0
}

findings contains finding("UNK-01", "critical", u.address, u.why, ["CC8.1"]) if {
	some u in input.unknown
}

matches(e, f) if {
	e.rule == f.rule
	e.resource == f.resource
}

refusal(e, f) := "critical findings cannot be waived" if f.severity == "critical"

else := "an owner is required" if trim_space(e.owner) == ""

else := "a reason of at least 10 characters is required" if count(trim_space(e.reason)) < 10

else := "an exception lasts 1 to 30 days" if not valid_days(e.days)

else := ""

valid_days(d) if {
	d >= 1
	d <= 30
}

waiver(f) := e if {
	some e in input.exceptions
	matches(e, f)
	refusal(e, f) == ""
}

results contains object.union(f, {"waived_by": w.owner, "waived_days": w.days, "refused": ""}) if {
	some f in findings
	w := waiver(f)
}

results contains object.union(f, {"waived_by": "", "waived_days": 0, "refused": refused(f)}) if {
	some f in findings
	not waiver(f)
}

refused(f) := concat("; ", {r |
	some e in input.exceptions
	matches(e, f)
	r := refusal(e, f)
	r != ""
})

default verdict := "pass"

verdict := "block" if {
	some r in results
	r.waived_by == ""
}

verdict := "pass with exceptions" if {
	count(results) > 0
	every r in results {
		r.waived_by != ""
	}
}
