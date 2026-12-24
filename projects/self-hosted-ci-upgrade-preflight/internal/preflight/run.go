package preflight

import (
	"fmt"
	"regexp"
	"slices"
	"strings"
)

type Report struct {
	Status   string    `json:"status"`
	Checks   []Check   `json:"checks"`
	Findings []Finding `json:"findings"`
	Causes   []Cause   `json:"causes"`
	Fixed    string    `json:"fixedValues"`
	Applied  []string  `json:"applied"`
	Remain   []Finding `json:"remaining"`
	Bundle   string    `json:"bundle"`
	// Before holds the failed checks that no failing workload points to, so the rollout alone would not reveal them.
	Before   []Finding `json:"before"`
	Headline string    `json:"headline"`
	// Verdict compares these values with the recorded ones.
	Verdict string `json:"verdict"`
}

// Run checks an install with the given values file, applies every values-file fix and checks the result again.
// The rollout is diagnosed only when it is the recorded one, because an edited file was never rolled out.
func Run(in Install, valuesText string) (Report, error) {
	v, err := ParseValues(valuesText)
	if err != nil {
		return Report{}, err
	}
	r := Report{Applied: []string{}, Causes: []Cause{}}
	r.Checks, r.Findings = Preflight(in, v)
	recorded, err := ParseValues(in.Values)
	if err != nil {
		return Report{}, err
	}
	_, base := Preflight(in, recorded)
	diagnosed := Diagnose(in.Rollout, base)
	if valuesText == in.Values {
		r.Causes = append(r.Causes, diagnosed...)
	}
	r.Fixed, err = Apply(valuesText, r.Findings)
	if err != nil {
		return Report{}, err
	}
	fv, err := ParseValues(r.Fixed)
	if err != nil {
		return Report{}, err
	}
	_, r.Remain = Preflight(in, fv)
	r.Findings = append([]Finding{}, r.Findings...)
	r.Remain = append([]Finding{}, r.Remain...)
	for _, f := range r.Findings {
		if f.Set != nil {
			r.Applied = append(r.Applied, f.Code)
		}
	}
	// Values nobody rolled out cannot settle a failure nobody has explained.
	var mystery []string
	for _, c := range diagnosed {
		if c.Code == "" {
			mystery = append(mystery, c.Component)
		}
	}
	unexplained := len(mystery) > 0
	r.Before = []Finding{}
	for _, f := range r.Findings {
		if !slices.ContainsFunc(r.Causes, func(c Cause) bool { return c.Code == f.Code }) {
			r.Before = append(r.Before, f)
		}
	}
	r.Headline = headline(r.Causes)
	r.Verdict = verdict(base, r, mystery)
	switch {
	case len(r.Findings) == 0 && !unexplained:
		r.Status = "ready"
	case len(r.Remain) == 0 && !unexplained:
		r.Status = "ready after values fix"
	default:
		r.Status = "blocked"
	}
	r.Bundle = bundle(in, r, valuesText)
	return r, nil
}

func headline(causes []Cause) string {
	known := 0
	for _, c := range causes {
		if c.Code != "" {
			known++
		}
	}
	s := fmt.Sprintf("%d root causes", known)
	if known == 1 {
		s = "1 root cause"
	}
	if n := len(causes) - known; n > 0 {
		s += fmt.Sprintf(", %d unexplained", n)
	}
	return s
}

func verdict(base []Finding, r Report, mystery []string) string {
	var cleared, edit, person, out []string
	for _, c := range r.Checks {
		if c.OK && slices.ContainsFunc(base, func(f Finding) bool { return f.Code == c.Code }) {
			cleared = append(cleared, c.Name)
		}
	}
	for _, f := range r.Findings {
		if f.Set != nil {
			edit = append(edit, f.Title+". "+f.Action)
		} else {
			person = append(person, f.Action)
		}
	}
	if len(cleared) > 0 {
		out = append(out, "Cleared: "+strings.Join(cleared, ", ")+".")
	}
	if len(edit) > 0 {
		out = append(out, "Fix in the values file: "+strings.Join(edit, " "))
	}
	if len(person) > 0 {
		out = append(out, "Still needs a person: "+strings.Join(person, " "))
	}
	if len(r.Findings) == 0 {
		out = append(out, "Every check passes.")
	}
	if len(mystery) > 0 {
		out = append(out, "The "+strings.Join(mystery, ", ")+" failure is still unexplained.")
	}
	return strings.Join(out, " ")
}

var secretLine = regexp.MustCompile(`(?i)((password|token|secret|apikey|api_key)\w*\s*[:=]\s*)\S+|(://[^/\s:]+:)[^@\s]+@`)

// Redact masks credentials before anything leaves the customer's cluster.
func Redact(s string) string {
	return secretLine.ReplaceAllStringFunc(s, func(m string) string {
		g := secretLine.FindStringSubmatch(m)
		if g[1] != "" {
			return g[1] + "[redacted]"
		}
		return g[3] + "[redacted]@"
	})
}

func bundle(in Install, r Report, values string) string {
	var b strings.Builder
	fmt.Fprintf(&b, "Support bundle: %s, %s -> %s\nStatus: %s\n", in.Name, orNone(in.From), Target.Version, r.Status)
	for _, part := range []struct {
		title     string
		explained bool
	}{{"Root causes", true}, {"Unexplained failures", false}} {
		title := "\n" + part.title + "\n"
		for _, c := range r.Causes {
			if (c.Code != "") == part.explained {
				fmt.Fprintf(&b, "%s- %s: %s (%d downstream)\n  log: %s\n", title, c.Component, c.Title, len(c.Symptoms), c.Log)
				title = ""
			}
		}
	}
	b.WriteString("\nFailed checks\n")
	for _, f := range r.Findings {
		fmt.Fprintf(&b, "- %s [%s] %s\n", f.Code, f.Owner, f.Title)
	}
	b.WriteString("\nValues file\n" + values)
	return Redact(b.String())
}

func orNone(s string) string {
	if s == "" {
		return "first install"
	}
	return s
}
