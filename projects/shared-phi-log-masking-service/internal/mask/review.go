package mask

import (
	"fmt"
	"slices"
	"strings"
)

type LineChange struct {
	Line     int      `json:"line"`
	Before   string   `json:"before"`
	After    string   `json:"after"`
	Exposed  []string `json:"exposed"`
	NewlyHid []string `json:"newly_masked"`
}

type Review struct {
	Verdict  string       `json:"verdict"`
	Comments []string     `json:"comments"`
	Exposed  int          `json:"exposed"`
	NewlyHid int          `json:"newly_masked"`
	Changes  []LineChange `json:"changes"`
}

// Compare runs both policies over the same sample traffic and reports what the proposed one would change.
func (m *Masker) Compare(lines []string, current, proposed Policy) Review {
	r := Review{Verdict: "safe", Comments: []string{}, Changes: []LineChange{}}
	exposedKinds := map[string]int{}
	for i, line := range lines {
		before, was := m.Line(line, current)
		after, is := m.Line(line, proposed)
		c := LineChange{Line: i + 1, Before: before, After: after, Exposed: missing(was, is), NewlyHid: missing(is, was)}
		for _, k := range c.Exposed {
			exposedKinds[k]++
		}
		r.Exposed += len(c.Exposed)
		r.NewlyHid += len(c.NewlyHid)
		if before != after {
			r.Changes = append(r.Changes, c)
		}
	}
	for _, k := range Kinds {
		if n := exposedKinds[k]; n > 0 {
			r.Comments = append(r.Comments, fmt.Sprintf("%d %s value(s) in the sample traffic would now reach the logs in clear text.", n, strings.ToUpper(k)))
		}
	}
	if exposedKinds["mbi"]+exposedKinds["ssn"] > 0 {
		r.Verdict = "block"
	} else if r.Exposed > 0 {
		r.Verdict = "needs a reason"
	}
	// A rule that protects nothing in today's sample can still leak tomorrow, so removing it blocks on its own.
	for _, k := range []string{"mbi", "ssn"} {
		if slices.Contains(current.Detect, k) && !slices.Contains(proposed.Detect, k) {
			r.Verdict = "block"
			r.Comments = append(r.Comments, strings.ToUpper(k)+" detection is turned off. No team may release without it.")
		}
	}
	for _, f := range proposed.SkipFields {
		if !slices.Contains(current.SkipFields, f) {
			r.Comments = append(r.Comments, fmt.Sprintf("Field %q is no longer checked. Anything a caller puts in it is logged as is.", f))
		}
	}
	if len(r.Comments) == 0 {
		r.Comments = append(r.Comments, "Nothing that is masked today would be exposed.")
	}
	return r
}

func missing(have, now []Match) []string {
	out := []string{}
	for _, h := range have {
		if !slices.ContainsFunc(now, func(n Match) bool { return n.start == h.start && n.end == h.end }) {
			out = append(out, h.Kind)
		}
	}
	return out
}
