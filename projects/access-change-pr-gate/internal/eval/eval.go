// Package eval is the regression gate. The cases were written alongside the rules, so a perfect score
// means "nothing broke", not "the rules catch everything".
package eval

import (
	"slices"

	"accessgate/internal/jit"
	"accessgate/internal/policy"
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
		for _, f := range policy.Lint([]policy.File{{Path: c.file, Content: c.src}}).Findings {
			if f.Severity != policy.Low && !slices.Contains(got, f.Rule) {
				got = append(got, f.Rule)
			}
		}
		slices.Sort(got)
		add(c.class, c.name, slices.Equal(got, c.want))
	}
	for _, c := range jitCases {
		_, status, _ := jit.Decide(c.text, jit.Keywords(c.text))
		add("JIT limits", c.text, status == c.want)
	}
	r.Passed = len(r.Failures) == 0
	return r
}
