# Promise 1: no stored file can be read by strangers.
package golive

pab_keys := ["block_public_acls", "ignore_public_acls", "block_public_policy", "restrict_public_buckets"]

# ---- AWS ----------------------------------------------------------------

buckets(s) := of_type(s, "aws_s3_bucket")

# The buckets a child resource belongs to: by name where the name is known, else by reference.
owners(s, child) := {b.address |
	some b in buckets(s)
	value(child, "bucket") == value(b, "bucket")
} if {
	is_string(value(child, "bucket"))
} else := {b.address |
	some b in buckets(s)
	base(b.address) in named(s, child, "bucket", "aws_s3_bucket")
	same_instance(child, b, count([x | some x in buckets(s); base(x.address) == base(b.address)]))
}

same_instance(_, _, 1)

same_instance(child, parent_resource, n) if {
	n > 1
	index_of(child) == index_of(parent_resource)
}

# The bucket a child opens: one of the plan's buckets, or a name from outside this plan.
target(s, child) := owners(s, child) if {
	count(owners(s, child)) > 0
} else := {sprintf("outside:%v", [object.get(child.change.after, "bucket", child.address)])}

blocks(s, t) := [p | some p in of_type(s, "aws_s3_bucket_public_access_block"); t in target(s, p)]

# A new bucket blocks public access by default, so no block resource means all four are on.
bucket_setting(s, t, key) := "yes" if {
	count(blocks(s, t)) == 0
	not startswith(t, "outside:")
	not stray_block(s)
} else := "open" if {
	count(blocks(s, t)) == 0
} else := flag(blocks(s, t)[0], key)

stray_block(s) if {
	some p in of_type(s, "aws_s3_bucket_public_access_block")
	count(owners(s, p)) == 0
	not is_string(value(p, "bucket"))
}

account_setting(s, key) := "open" if {
	s.account == null
} else := "yes" if {
	s.account[key] == true
} else := "no"

# The strictest of the bucket's and the account's setting wins.
effective(s, t, key) := or3(bucket_setting(s, t, key), account_setting(s, key))

# An account that refuses public policies never lets one be stored.
policy_harmless(s, t) := "yes" if {
	account_setting(s, "block_public_policy") == "yes"
} else := effective(s, t, "restrict_public_buckets")

acl_harmless(s, t) := "yes" if {
	account_setting(s, "block_public_acls") == "yes"
} else := effective(s, t, "ignore_public_acls")

judge(public, harmless) := "good" if {
	public == "no"
} else := "good" if {
	harmless == "yes"
} else := "bad" if {
	public == "yes"
	harmless == "no"
} else := "open"

files_aws(s) := policy_findings(s) | acl_findings(s)

bucket_policies(s) := [[c, "policy"] | some c in of_type(s, "aws_s3_bucket_policy")]

inline_policies(s) := [[c, "policy"] | some c in buckets(s); configured(s, c)[1].expressions.policy]

policy_findings(s) := {f |
	some pair in array.concat(bucket_policies(s), inline_policies(s))
	c := pair[0]
	some t in policy_target(s, c)
	public := policy_public(c)
	state := judge(public.answer, policy_harmless(s, t))
	state != "good"
	f := policy_finding(s, c, t, state, public)
}

policy_target(s, c) := {c.address} if {
	c.type == "aws_s3_bucket"
} else := target(s, c)

policy_public(c) := {"answer": "open", "statement": ""} if {
	unknown(c, "policy")
} else := {"answer": "yes", "statement": json.marshal(open_statements[0])} if {
	open_statements := [st | some st in statements(c.change.after.policy); public_statement(st)]
	count(open_statements) > 0
} else := {"answer": "no", "statement": ""} if {
	json.is_valid(c.change.after.policy)
} else := {"answer": "open", "statement": ""}

statements(text) := doc.Statement if {
	doc := json.unmarshal(text)
	is_array(doc.Statement)
} else := [doc.Statement] if {
	doc := json.unmarshal(text)
	is_object(doc.Statement)
} else := []

public_statement(st) if {
	st.Effect == "Allow"
	anyone(st)
	not fixed_condition(st)
}

anyone(st) if st.NotPrincipal

anyone(st) if st.Principal == "*"

anyone(st) if {
	some p in as_list(st.Principal.AWS)
	regex.match(`[*?]`, p)
}

as_list(x) := x if is_array(x) else := [x]

positive_operators := {"stringequals", "stringequalsignorecase", "arnequals", "stringlike", "arnlike", "ipaddress"}

# The keys the S3 page lists as able to make a grant non-public when their values are fixed.
fixed_keys := {
	"aws:principalorgid", "aws:sourcevpc", "aws:sourcevpce", "aws:sourceaccount", "aws:sourceowner",
	"aws:userid", "aws:sourceip", "s3:dataaccesspointarn",
}

fixed_condition(st) if {
	some operator, pairs in st.Condition
	lower(operator) in positive_operators
	some key, values in pairs
	lower(key) in fixed_keys
	every v in as_list(values) {
		fixed_value(lower(key), v)
	}
}

fixed_value("aws:sourceip", v) if {
	not contains(v, "*")
	narrow(v)
}

fixed_value(key, v) if {
	key != "aws:sourceip"
	not regex.match(`[*?]|\$\{`, v)
}

# Broader than /8 (IPv4) or /32 (IPv6) counts as the public.
narrow(v) if not contains(v, "/")

narrow(v) if {
	not contains(v, ":")
	to_number(split(v, "/")[1]) >= 8
}

narrow(v) if {
	contains(v, ":")
	to_number(split(v, "/")[1]) >= 32
}

policy_finding(s, c, t, "bad", public) := {
	"state": "bad", "order": 1, "address": c.address, "attribute": "policy", "value": public.statement,
	"reason": sprintf("Anyone on the internet could read %s.", [s.holds]),
	"way_out": "Name who may read, or turn on the bucket's public access block.",
}

policy_finding(s, c, t, "open", public) := {
	"state": "open", "order": 2, "address": c.address, "attribute": "policy", "value": "known only after apply",
	"reason": sprintf("The plan cannot show who may read %s: the access policy is only written during apply.", [s.holds]),
	"way_out": "Write the bucket's address from its fixed name, so the policy is known before apply.",
	"note": source(s, c, "policy"),
} if {
	unknown(c, "policy")
}

policy_finding(s, c, t, "open", public) := {
	"state": "open", "order": 3, "address": c.address, "attribute": "policy", "value": public.statement,
	"reason": sprintf("Whether strangers could read %s depends on a setting this plan and record do not show.", [s.holds]),
	"way_out": "Turn on restrict_public_buckets for this bucket, so the answer is in the plan.",
} if {
	not unknown(c, "policy")
}

public_acls := {"public-read", "public-read-write", "authenticated-read"}

acl_resources(s) := [c |
	some c in changes(s)
	c.type in {"aws_s3_bucket_acl", "aws_s3_object", "aws_s3_bucket"}
	configured(s, c)[1].expressions.acl
]

acl_public(c) := "open" if {
	unknown(c, "acl")
} else := "yes" if {
	c.change.after.acl in public_acls
} else := "no"

acl_findings(s) := {f |
	some c in acl_resources(s)
	some t in policy_target(s, c)
	state := judge(acl_public(c), acl_harmless(s, t))
	state != "good"
	f := {
		"state": state, "order": 4, "address": c.address, "attribute": "acl", "value": object.get(c.change.after, "acl", "known only after apply"),
		"reason": acl_reason(s, state), "way_out": "Remove the public access list, or turn on ignore_public_acls.",
	}
}

acl_reason(s, "bad") := sprintf("Anyone on the internet could read %s.", [s.holds])

acl_reason(s, "open") := sprintf("The plan cannot show whether strangers could read %s.", [s.holds])

# ---- Google -------------------------------------------------------------

gbuckets(s) := of_type(s, "google_storage_bucket")

gowners(s, child) := {b.address |
	some b in gbuckets(s)
	value(child, "bucket") == value(b, "name")
} if {
	is_string(value(child, "bucket"))
} else := {b.address |
	some b in gbuckets(s)
	base(b.address) in named(s, child, "bucket", "google_storage_bucket")
	same_instance(child, b, count([x | some x in gbuckets(s); base(x.address) == base(b.address)]))
}

org_prevention(s) := "open" if {
	s.account == null
} else := "yes" if {
	s.account.public_access_prevention_enforced == true
} else := "no"

bucket_prevention(b) := "open" if {
	unknown(b, "public_access_prevention")
} else := "yes" if {
	b.change.after.public_access_prevention == "enforced"
} else := "no"

prevention(s, child) := found if {
	org_prevention(s) == "yes"
	found := {"answer": "yes", "bucket": ""}
} else := {"answer": or3(bucket_prevention(b), org_prevention(s)), "bucket": b.address} if {
	some b in gbuckets(s)
	b.address in gowners(s, child)
} else := {"answer": "open", "bucket": ""}

public_members := {"allUsers", "allAuthenticatedUsers"}

# [resource, attribute, member] for every grant; "?" stands for a member only known after apply.
grants(s) := {[c, "member", m] |
	some c in changes(s)
	c.type == "google_storage_bucket_iam_member"
	m := one_value(c, "member")
} | {[c, "members", m] |
	some c in of_type(s, "google_storage_bucket_iam_binding")
	some m in many_values(c, "members")
} | {[c, "policy_data", m] |
	some c in of_type(s, "google_storage_bucket_iam_policy")
	some m in policy_members(c)
} | {[c, "entity", m] |
	some c in changes(s)
	c.type in {"google_storage_bucket_access_control", "google_storage_default_object_access_control", "google_storage_object_access_control"}
	m := one_value(c, "entity")
} | {[c, "role_entity", m] |
	some c in of_type(s, "google_storage_bucket_acl")
	some entry in many_values(c, "role_entity")
	m := trim_prefix(trim_prefix(trim_prefix(entry, "READER:"), "WRITER:"), "OWNER:")
} | {[c, "predefined_acl", "allUsers"] |
	some c in of_type(s, "google_storage_bucket_acl")
	c.change.after.predefined_acl in {"publicRead", "publicReadWrite"}
} | {[c, "predefined_acl", "allAuthenticatedUsers"] |
	some c in of_type(s, "google_storage_bucket_acl")
	c.change.after.predefined_acl == "authenticatedRead"
}

one_value(c, attr) := "?" if {
	unknown(c, attr)
} else := c.change.after[attr]

many_values(c, attr) := ["?"] if {
	unknown(c, attr)
} else := [m | some i, v in c.change.after[attr]; m := list_item(c, attr, i, v)]

list_item(c, attr, i, v) := "?" if {
	c.change.after_unknown[attr][i] == true
} else := v

policy_members(c) := ["?"] if {
	unknown(c, "policy_data")
} else := [m | some binding in json.unmarshal(c.change.after.policy_data).bindings; some m in binding.members]

publicness("?") := "open"

publicness(m) := "yes" if m in public_members

publicness(m) := "no" if {
	m != "?"
	not m in public_members
}

files_google(s) := {f |
	some grant in grants(s)
	[c, attr, m] := grant
	stops := prevention(s, c)
	state := judge(publicness(m), stops.answer)
	state != "good"
	f := grant_finding(s, c, attr, m, state, stops)
}

grant_finding(s, c, attr, "allUsers", "bad", _) := {
	"state": "bad", "order": 1, "address": c.address, "attribute": attr, "value": "allUsers",
	"reason": sprintf("Anyone on the internet could read %s.", [s.holds]),
	"way_out": "Name who may read, and set public_access_prevention to enforced.",
}

grant_finding(s, c, attr, "allAuthenticatedUsers", "bad", _) := {
	"state": "bad", "order": 1, "address": c.address, "attribute": attr, "value": "allAuthenticatedUsers",
	"reason": sprintf("Anyone with any Google account could read %s.", [s.holds]),
	"way_out": "Name who may read, and set public_access_prevention to enforced.",
}

grant_finding(s, c, attr, "?", "open", _) := {
	"state": "open", "order": 2, "address": c.address, "attribute": attr, "value": "known only after apply",
	"reason": sprintf("Who may read %s is only known after apply.", [s.holds]),
	"way_out": "Write the reader as fixed text, or enforce public access prevention on the bucket.",
	"note": source(s, c, attr),
}

grant_finding(s, c, attr, m, "open", stops) := {
	"state": "open", "order": 3, "address": c.address, "attribute": attr, "value": m,
	"reason": sprintf("A grant to everyone is planned for %s, and %s.", [s.holds, missing(s, stops)]),
	"way_out": "Set public_access_prevention to enforced on the bucket, so the plan itself answers.",
} if {
	m in public_members
}

missing(s, _) := "what this project enforces is not on record" if {
	s.account == null
} else := "the plan does not show whether the bucket prevents public access"
