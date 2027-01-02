# Reading a plan: what is known, what is only known after apply, and which resource points at which.
package golive

changes(s) := [c |
	some c in s.plan.resource_changes
	c.mode == "managed"
	c.change.actions != ["delete"]
]

of_type(s, type) := [c | some c in changes(s); c.type == type]

unknown(c, attr) if c.change.after_unknown[attr] == true

value(c, attr) := c.change.after[attr] if not unknown(c, attr)

# "yes", "no" or "open". A value nobody set and that apply does not fill in is off.
flag(c, attr) := "open" if {
	unknown(c, attr)
} else := "yes" if {
	c.change.after[attr] == true
} else := "no"

or3(a, b) := "yes" if {
	"yes" in {a, b}
} else := "open" if {
	"open" in {a, b}
} else := "no"

and3(a, b) := "no" if {
	"no" in {a, b}
} else := "open" if {
	"open" in {a, b}
} else := "yes"

base(address) := regex.replace(address, `\[[^\]]*\]`, "")

index_of(c) := c.index if c.index != null else := -1

# Every module of the configuration with the address prefix of its resources.
modules(s) := [[prefix, m] |
	walk(s.plan.configuration.root_module, [path, m])
	is_module_path(path)
	prefix := concat("", [sprintf("module.%s.", [path[i + 1]]) | some i, step in path; step == "module_calls"; i % 3 == 0])
]

is_module_path(path) if {
	count(path) % 3 == 0
	every i, step in path {
		module_step(i % 3, step)
	}
}

module_step(0, "module_calls")

module_step(1, _)

module_step(2, "module")

configured(s, c) := [prefix, r] if {
	some pair in modules(s)
	prefix := pair[0]
	some r in object.get(pair[1], "resources", [])
	concat("", [prefix, r.address]) == base(c.address)
}

references(s, c, attr) := object.get(configured(s, c)[1], ["expressions", attr, "references"], [])

# The resources of one type that a reference list names, following each/count and variables two modules up.
named(s, c, attr, type) := found if {
	[prefix, r] := configured(s, c)
	refs := expand(r, object.get(r, ["expressions", attr, "references"], []))
	direct := {concat("", [prefix, two_parts(ref)]) | some ref in refs; startswith(ref, concat("", [type, "."]))}
	up := {a | some ref in refs; startswith(ref, "var."); some a in through_variable(s, prefix, trim_prefix(ref, "var."), type)}
	found := direct | up
} else := set()

expand(r, refs) := array.concat(refs, extra) if {
	some ref in refs
	startswith(ref, "each.")
	extra := object.get(r, ["for_each_expression", "references"], [])
} else := refs

two_parts(ref) := concat(".", [parts[0], split(parts[1], "[")[0]]) if parts := split(ref, ".")

through_variable(s, prefix, name, type) := one | two if {
	one := {concat("", [outer, two_parts(ref)]) |
		some ref in passed(s, prefix, name)
		startswith(ref, concat("", [type, "."]))
		outer := parent(prefix)
	}
	two := {concat("", [parent(parent(prefix)), two_parts(ref2)]) |
		some ref in passed(s, prefix, name)
		startswith(ref, "var.")
		some ref2 in passed(s, parent(prefix), trim_prefix(ref, "var."))
		startswith(ref2, concat("", [type, "."]))
	}
}

parent(prefix) := regex.replace(prefix, `module\.[^.]+\.$`, "")

passed(s, prefix, name) := refs if {
	some pair in modules(s)
	pair[0] == parent(prefix)
	call := regex.find_all_string_submatch_n(`module\.([^.]+)\.$`, prefix, 1)[0][1]
	refs := object.get(pair[1], ["module_calls", call, "expressions", name, "references"], [])
} else := []

# Where an unknown value comes from, read from the configuration part of the plan.
source(s, c, attr) := sprintf("Terraform builds it from %s.", [concat(" and ", sort(names))]) if {
	[prefix, _] := configured(s, c)
	data_refs := {ref | some ref in references(s, c, attr); startswith(ref, "data.")}
	inner := {ref |
		some pair in modules(s)
		pair[0] == prefix
		some r in pair[1].resources
		some d in data_refs
		startswith(d, r.address)
		walk(r.expressions, [_, node])
		some ref in node.references
		regex.match(`^(aws|google)_[a-z0-9_]+\.[^.]+\.`, ref)
	}
	plain := {ref | some ref in references(s, c, attr); regex.match(`^(aws|google)_[a-z0-9_]+\.[^.]+\.`, ref)}
	names := inner | plain
	count(names) > 0
} else := ""
