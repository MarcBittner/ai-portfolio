# Promise 3: only a service's own repository can release it.
package golive

github := "token.actions.githubusercontent.com"

full_name(s) := sprintf("%s/%s", [s.repo.owner, s.repo.name])

# A subject claim names the repository by name, or by name and numeric id.
own_prefixes(s) := {
	sprintf("repo:%s:", [full_name(s)]),
	sprintf("repo:%s@%s/%s@%s:", [s.repo.owner, s.repo.owner_id, s.repo.name, s.repo.repo_id]),
}

own_subject(s, v) if {
	some prefix in own_prefixes(s)
	startswith(v, prefix)
}

# ---- AWS ----------------------------------------------------------------

trusts_outside(_, c) if {
	c.type == "aws_iam_role"
	unknown(c, "assume_role_policy")
}

trusts_outside(_, c) if {
	c.type == "aws_iam_role"
	some st in statements(c.change.after.assume_role_policy)
	release_statement(st)
}

trusts_outside(_, c) if c.type in {"google_iam_workload_identity_pool_provider", "google_service_account_iam_member", "google_service_account_iam_binding"}

release_statement(st) if {
	st.Effect == "Allow"
	github_statement(st)
}

release_statement(st) if {
	st.Effect == "Allow"
	anyone(st)
}

github_statement(st) if {
	some p in as_list(st.Principal.Federated)
	contains(p, github)
}

pins_repository(s, st) if {
	some operator, pairs in st.Condition
	lower(operator) in {"stringequals", "stringlike"}
	some key, values in pairs
	lower(key) == concat(":", [github, "sub"])
	count(as_list(values)) > 0
	every v in as_list(values) {
		own_subject(s, v)
	}
}

subjects(st) := [v |
	some pairs in st.Condition
	some key, values in pairs
	lower(key) == concat(":", [github, "sub"])
	some v in as_list(values)
]

release_aws(s) := role_findings(s) | other_principal_findings(s)

role_findings(s) := unknown_roles | open_roles if {
	unknown_roles := {f |
		some c in of_type(s, "aws_iam_role")
		unknown(c, "assume_role_policy")
		f := {
			"state": "open", "order": 2, "address": c.address, "attribute": "assume_role_policy", "value": "known only after apply",
			"reason": "Who can release this service is only written during apply.",
			"way_out": "Write the sign-in provider's ARN from the account number, so the trust policy is known before apply.",
			"note": source(s, c, "assume_role_policy"),
		}
	}
	open_roles := {f |
		some c in of_type(s, "aws_iam_role")
		some st in statements(c.change.after.assume_role_policy)
		release_statement(st)
		not pins_repository(s, st)
		f := {
			"state": "bad", "order": 1, "address": c.address, "attribute": "assume_role_policy",
			"value": concat(", ", sorted_or_none(subjects(st))),
			"reason": who_else(s, subjects(st)),
			"way_out": sprintf("Test the sub claim for repo:%s:* and nothing wider.", [full_name(s)]),
		}
	}
}

sorted_or_none([]) := ["no sub condition"]

sorted_or_none(values) := values if count(values) > 0

who_else(_, []) := "Any repository on GitHub could release this service."

who_else(s, values) := "Other repositories of the organization could release this service." if {
	count(values) > 0
	some v in values
	startswith(v, sprintf("repo:%s/", [s.repo.owner]))
	regex.match(`^repo:[^:]*[*?]`, v)
} else := "A repository that is not this service's own could release it." if count(values) > 0

# A release role that also lets an account in is a second way to release, and this rule does not follow it.
other_principal_findings(s) := {f |
	some c in of_type(s, "aws_iam_role")
	all := statements(c.change.after.assume_role_policy)
	some g in all
	github_statement(g)
	some st in all
	st.Effect == "Allow"
	not anyone(st)
	some p in as_list(st.Principal.AWS)
	f := {
		"state": "open", "order": 3, "address": c.address, "attribute": "assume_role_policy", "value": p,
		"reason": "The release role also lets an AWS principal in, and this rule does not follow who that is.",
		"way_out": "Give people and other jobs a role of their own.",
	}
}

# ---- Google -------------------------------------------------------------

providers(s) := [p |
	some p in of_type(s, "google_iam_workload_identity_pool_provider")
	issuer := object.get(p.change.after, ["oidc", 0, "issuer_uri"], "")
	contains(issuer, github)
]

claim_of(p, "assertion", name) := name

claim_of(p, "attribute", name) := trim_prefix(mapped, "assertion.") if {
	mapped := p.change.after.attribute_mapping[concat(".", ["attribute", name])]
	regex.match(`^assertion\.[a-z_]+$`, mapped)
}

# One clause of a condition: what does it say about which repository?
clause_says(s, p, text) := says if {
	[_, scope, name, v] := regex.find_all_string_submatch_n(`^\s*(assertion|attribute)\.([A-Za-z_]+)\s*==\s*['"]([^'"]*)['"]\s*$`, text, 1)[0]
	says := claim_says(s, claim_of(p, scope, name), v)
} else := "unreadable"

claim_says(s, "repository_id", v) := "own" if v == s.repo.repo_id else := "other"

claim_says(s, "repository", v) := "own" if v == full_name(s) else := "other"

claim_says(s, "sub", v) := "own" if own_subject(s, v) else := "other"

claim_says(s, "repository_owner", v) := "owner" if v == s.repo.owner else := "other"

claim_says(s, "repository_owner_id", v) := "owner" if v == s.repo.owner_id else := "other"

claim_says(_, claim, _) := "broad" if not claim in {"repository_id", "repository", "sub", "repository_owner", "repository_owner_id"}

# "own", "other", "owner" (the whole organization), "broad" (anything) or "unreadable".
condition_says(s, p) := "unreadable" if {
	unknown(p, "attribute_condition")
} else := "broad" if {
	object.get(p.change.after, "attribute_condition", null) in {null, ""}
} else := "unreadable" if {
	regex.match(`\|\||!`, p.change.after.attribute_condition)
} else := first_of(said) if {
	said := {clause_says(s, p, part) | some part in split(p.change.after.attribute_condition, "&&")}
}

first_of(said) := "own" if {
	"own" in said
} else := "other" if {
	"other" in said
} else := "unreadable" if {
	"unreadable" in said
} else := "owner" if {
	"owner" in said
} else := "broad"

release_roles := {"roles/iam.workloadIdentityUser", "roles/iam.serviceAccountTokenCreator"}

# [resource, member] for everybody from a pool who may act as the release account.
actors(s) := {[c, m] |
	some c in of_type(s, "google_service_account_iam_member")
	role_counts(c)
	m := one_value(c, "member")
	from_pool(m)
} | {[c, m] |
	some c in of_type(s, "google_service_account_iam_binding")
	role_counts(c)
	some m in many_values(c, "members")
	from_pool(m)
} | {[c, m] |
	some c in of_type(s, "google_project_iam_member")
	m := one_value(c, "member")
	from_pool(m)
}

role_counts(c) if c.change.after.role in release_roles

role_counts(c) if unknown(c, "role")

from_pool("?")

from_pool(m) if regex.match(`^principal(Set)?://iam\.googleapis\.com/`, m)

pool_of(m) := split(split(m, "/workloadIdentityPools/")[1], "/")[0]

same_pool(_, "?")

same_pool(p, m) if {
	m != "?"
	unknown(p, "workload_identity_pool_id")
}

same_pool(p, m) if {
	m != "?"
	p.change.after.workload_identity_pool_id == pool_of(m)
}

member_says(_, _, "?") := "unreadable"

member_says(s, p, m) := says if {
	m != "?"
	rest := split(m, "/workloadIdentityPools/")[1]
	parts := split(rest, "/")
	says := path_says(s, p, array.slice(parts, 1, count(parts)))
}

path_says(_, _, ["*"]) := "broad"

path_says(s, p, path) := says if {
	startswith(path[0], "attribute.")
	claim := claim_of(p, "attribute", trim_prefix(path[0], "attribute."))
	says := claim_says(s, claim, concat("/", array.slice(path, 1, count(path))))
}

path_says(s, p, path) := says if {
	path[0] == "subject"
	p.change.after.attribute_mapping["google.subject"] == "assertion.sub"
	says := claim_says(s, "sub", concat("/", array.slice(path, 1, count(path))))
}

path_says(_, p, path) := "unreadable" if not known_path(p, path)

known_path(_, ["*"])

known_path(p, path) if claim_of(p, "attribute", trim_prefix(path[0], "attribute."))

known_path(p, path) if {
	path[0] == "subject"
	p.change.after.attribute_mapping["google.subject"] == "assertion.sub"
}

# Both doors have to be passed, so either one naming the repository is enough.
joined(condition, binding) := "good" if {
	"own" in {condition, binding}
} else := "open" if {
	"unreadable" in {condition, binding}
} else := "bad"

release_google(s) := pair_findings(s) | outside_pool_findings(s) | account_policy_findings(s)

pair_findings(s) := {f |
	some p in providers(s)
	some actor in actors(s)
	[c, m] := actor
	same_pool(p, m)
	condition := condition_says(s, p)
	binding := member_says(s, p, m)
	state := joined(condition, binding)
	state != "good"
	f := google_finding(s, p, c, m, state, condition, binding)
}

google_finding(s, p, c, m, "bad", condition, binding) := {
	"state": "bad", "order": 1, "address": c.address, "attribute": "member", "value": m,
	"reason": google_reason(condition, binding),
	"way_out": sprintf("End the member in /attribute.repository_id/%s, or name that number in the provider's condition.", [s.repo.repo_id]),
	"also": {"address": p.address, "attribute": "attribute_condition", "value": object.get(p.change.after, "attribute_condition", "not set")},
}

google_finding(s, p, c, "?", "open", _, _) := {
	"state": "open", "order": 2, "address": c.address, "attribute": "member", "value": "known only after apply",
	"reason": "Who may act as the release account is only known after apply.",
	"way_out": "Write the member from the project number and the pool's fixed id, ending in the repository's number.",
	"note": source(s, c, "member"),
}

google_finding(s, p, c, m, "open", _, _) := {
	"state": "open", "order": 3, "address": p.address, "attribute": "attribute_condition",
	"value": object.get(p.change.after, "attribute_condition", "known only after apply"),
	"reason": "The provider's condition is written in a way this rule does not read.",
	"way_out": "Join plain equals tests with &&, one of them on assertion.repository_id.",
} if {
	m != "?"
}

google_reason(_, "other") := "A repository that is not this service's own may act as the release account."

google_reason("other", binding) := "A repository that is not this service's own may act as the release account." if binding != "other"

google_reason("owner", binding) := "Every repository of the organization could release this service." if binding != "other"

google_reason("broad", binding) := "Any repository on GitHub could release this service." if binding != "other"

# A binding to a pool whose provider is not in this plan: only the member itself can prove anything.
outside_pool_findings(s) := {f |
	some actor in actors(s)
	[c, m] := actor
	not has_provider(s, m)
	not names_own(s, m)
	f := {
		"state": "open", "order": 4, "address": c.address, "attribute": "member", "value": m,
		"reason": "The pool's sign-in rules are not in this plan.",
		"way_out": sprintf("End the member in /attribute.repository_id/%s.", [s.repo.repo_id]),
	}
}

has_provider(s, m) if {
	some p in providers(s)
	same_pool(p, m)
}

names_own(s, m) if endswith(m, concat("", ["/attribute.repository_id/", s.repo.repo_id]))

account_policy_findings(s) := {f |
	some c in of_type(s, "google_service_account_iam_policy")
	f := {
		"state": "open", "order": 5, "address": c.address, "attribute": "policy_data", "value": c.type,
		"reason": "This rule does not read a whole account policy.",
		"way_out": "Grant the release account with an iam_member resource.",
	}
}
