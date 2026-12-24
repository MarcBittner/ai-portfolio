package plan

import (
	"fmt"
	"slices"
	"strings"

	"consentpath/internal/openapi"
)

// StarterRules writes a rules file to begin with. Every guess in it is marked for a person to check.
func StarterRules(d *openapi.Doc, g Graph) string {
	subject, start := mostUsed(d, g)
	read, list := "", ""
	for _, op := range d.Ops {
		takes := slices.ContainsFunc(g.Edges, func(e Edge) bool { return e.To == op.ID && e.From == start && strings.HasSuffix(e.Output, ":"+subject) })
		if op.Method != "GET" || !takes {
			continue
		}
		if words := strings.ToLower(op.ID + " " + op.Path); strings.Contains(words, "event") || strings.Contains(words, "log") || strings.Contains(words, "history") {
			list = op.ID
		} else if read == "" {
			read = op.ID
		}
	}
	mark := func(v string) string {
		if v == "" {
			return "CHANGE_ME   # not found in the file"
		}
		return v
	}
	var b strings.Builder
	fmt.Fprintf(&b, "# A start, written from the OpenAPI file. Check every line; the rules are yours to write.\nversion: 1\n\njudge:\n")
	fmt.Fprintf(&b, "  subject: %s\n  started_by: %s\n  name: Child\n  read: %s\n", mark(subject), mark(start), mark(read))
	eventsCall := "CHANGE_ME"
	if list != "" {
		eventsCall = list
	}
	fmt.Fprintf(&b, "  events: {call: %s, list: events, order: seq, type: type}   # the names of the fields in your event list\n\nrules:\n", eventsCall)
	fmt.Fprintf(&b, "  - id: one-customer\n    kind: one_customer\n    rule: What one customer started, no other customer reads or changes.\n    field: customer   # the event field that says which customer acted\n    broken: \"{intruder} used something of {owner}.\"\n    calls: [%s]\n", strings.Join(users(g, start, subject), ", "))
	for _, op := range d.Ops {
		words := strings.ToLower(op.ID + " " + op.Summary)
		if op.Method == "DELETE" || strings.Contains(words, "withdraw") || strings.Contains(words, "revoke") || strings.Contains(words, "cancel") {
			fmt.Fprintf(&b, "\n  # %s ends something. Which event must never follow it?\n  # - id: after-%s\n  #   kind: final\n  #   rule: ...\n  #   after: {event: ...}\n  #   never: {event: ...}\n  #   broken: ...\n  #   calls: [%s]\n", op.ID, slug(op.ID), op.ID)
		}
		if strings.Contains(words, "approve") || strings.Contains(words, "consent") && op.Method == "POST" {
			fmt.Fprintf(&b, "\n  # %s may need something first. Which event must come before it?\n  # - id: before-%s\n  #   kind: needs\n  #   rule: ...\n  #   when: {event: ...}\n  #   needs: {event: ...}\n  #   broken: ...\n  #   calls: [%s]\n", op.ID, slug(op.ID), op.ID)
		}
	}
	return b.String()
}

func slug(id string) string {
	var b strings.Builder
	for i, r := range id {
		switch {
		case r >= 'A' && r <= 'Z':
			if i > 0 && b.Len() > 0 && !strings.HasSuffix(b.String(), "-") {
				b.WriteByte('-')
			}
			b.WriteRune(r + 32)
		case r >= 'a' && r <= 'z', r >= '0' && r <= '9':
			b.WriteRune(r)
		case b.Len() > 0 && !strings.HasSuffix(b.String(), "-"):
			b.WriteByte('-')
		}
	}
	return strings.Trim(b.String(), "-")
}

func users(g Graph, start, field string) []string {
	var out []string
	for _, e := range g.Edges {
		if e.From == start && strings.HasSuffix(e.Output, ":"+field) && !slices.Contains(out, e.To) {
			out = append(out, e.To)
		}
	}
	return out
}

// mostUsed is the id that most other calls take, and the POST that gives it.
func mostUsed(d *openapi.Doc, g Graph) (field, call string) {
	best := 0
	for _, op := range d.Ops {
		if op.Method != "POST" {
			continue
		}
		for _, out := range op.Outputs {
			if n := len(users(g, op.ID, out.Path)); n > best && out.In == "body" {
				best, field, call = n, out.Path, op.ID
			}
		}
	}
	return field, call
}
