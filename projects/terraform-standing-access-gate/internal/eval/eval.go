// Package eval is the regression gate. The cases were written alongside the rules, so a perfect score
// means "nothing broke", not "the rules catch everything".
package eval

import (
	"slices"
	"time"

	"standinggate/internal/grant"
	"standinggate/internal/policy"
)

type Class struct {
	Class  string `json:"class"`
	Cases  int    `json:"cases"`
	Passed int    `json:"passed"`
}

type Report struct {
	Classes  []Class  `json:"classes"`
	Failures []string `json:"failures"`
	Passed   bool     `json:"passed"`
}

func Run() Report {
	r := Report{Failures: []string{}}
	add := func(class, name string, ok bool) {
		i := slices.IndexFunc(r.Classes, func(c Class) bool { return c.Class == class })
		if i < 0 {
			r.Classes = append(r.Classes, Class{Class: class})
			i = len(r.Classes) - 1
		}
		r.Classes[i].Cases++
		if ok {
			r.Classes[i].Passed++
		} else {
			r.Failures = append(r.Failures, class+": "+name)
		}
	}
	for _, c := range ruleCases {
		got := []string{}
		for _, f := range policy.Lint([]policy.File{{Path: "case.tf", Content: c.src}}).Findings {
			got = append(got, f.Rule)
		}
		slices.Sort(got)
		add(c.class, c.name, slices.Equal(slices.Compact(got), c.want))
	}
	for _, c := range grantCases {
		_, status, _ := grant.Decide(c.text, grant.Keywords(c.text))
		add("Grant limits", c.text, status == c.want)
	}
	for _, task := range grant.Tasks {
		src := grant.Terraform("0001", "dana", grant.Intent{Task: task, Service: "wallet", Minutes: 60}, time.Unix(0, 0))
		add("Suggested grant passes the gate", task, policy.Lint([]policy.File{{Path: "jit.tf", Content: src}}).Verdict == "pass")
	}
	r.Passed = len(r.Failures) == 0
	return r
}
