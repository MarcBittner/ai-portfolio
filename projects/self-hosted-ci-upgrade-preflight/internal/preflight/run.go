package preflight

import (
	"fmt"
	"regexp"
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
	if valuesText == in.Values {
		r.Causes = append(r.Causes, Diagnose(in.Rollout, r.Findings)...)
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
	unexplained := false
	for _, c := range r.Causes {
		unexplained = unexplained || c.Code == ""
	}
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
	fmt.Fprintf(&b, "Support bundle: %s, %s -> %s\nStatus: %s\n\nRoot causes\n", in.Name, orNone(in.From), Target.Version, r.Status)
	for _, c := range r.Causes {
		fmt.Fprintf(&b, "- %s: %s (%d downstream)\n  log: %s\n", c.Component, c.Title, len(c.Symptoms), c.Log)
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
