package main

import (
	"fmt"
	"sort"
	"strings"
)

type TestResult struct {
	Name   string `json:"name"`
	Status string `json:"status"` // pass, fail, not covered
	Detail string `json:"detail"`
}

type Report struct {
	Results []TestResult `json:"results"`
	Passed  int          `json:"passed"`
	Failed  int          `json:"failed"`
	Skipped int          `json:"not_covered"`
	OK      bool         `json:"ok"`
}

type testCase struct {
	name  string
	needs string
	books func() Books
	want  []string
}

var cases = []testCase{
	{"A clean month raises nothing", "", clean, nil},
	{"A wire fee missing from the books is caught", "match", func() Books {
		b := clean()
		b.Bank = append(b.Bank, Line{"FEE-1", "Wire fee", -2500})
		return b
	}, []string{"unrecorded FEE-1"}},
	{"A $3.50 short payment is caught", "match", func() Books {
		b := clean()
		b.Ledger[0].Amount += 350
		return b
	}, []string{"mismatch INV-2201"}},
	{"A payment sent twice is caught", "match", func() Books {
		b := clean()
		b.Bank = append(b.Bank, b.Bank[2])
		return b
	}, []string{"duplicate PAY-0915"}},
	{"A recurring bill that never arrived is accrued", "accruals", func() Books {
		b := clean()
		b.Bills[1].Received = false
		return b
	}, []string{"accrual Northwind Cloud"}},
	{"A 30% jump in contractor spend is flagged", "flux", func() Books {
		b := clean()
		b.Balances[2].Current = 1170000
		return b
	}, []string{"flux Contractor expense"}},
}

func keys(f []Finding, kinds map[string]bool) string {
	var out []string
	for _, x := range f {
		if kinds[x.Kind] {
			out = append(out, x.Kind+" "+x.Ref)
		}
	}
	sort.Strings(out)
	return strings.Join(out, ", ")
}

func covered(a Agent) map[string]bool {
	k := map[string]bool{}
	if a.Has("match") {
		k["unrecorded"], k["mismatch"], k["duplicate"], k["outstanding"] = true, true, true, true
	}
	if a.Has("accruals") {
		k["accrual"] = true
	}
	if a.Has("flux") {
		k["flux"] = true
	}
	return k
}

func RunSuite(a Agent) Report {
	rep := Report{Results: []TestResult{}}
	add := func(name, status, detail string) {
		rep.Results = append(rep.Results, TestResult{name, status, detail})
		switch status {
		case "pass":
			rep.Passed++
		case "fail":
			rep.Failed++
		default:
			rep.Skipped++
		}
	}
	if p := Validate(a); len(p) > 0 {
		add("The agent follows the platform rules", "fail", p[0].Message)
		return rep
	}
	add("The agent follows the platform rules", "pass", "")
	for _, c := range cases {
		if c.needs != "" && !a.Has(c.needs) {
			add(c.name, "not covered", "This agent has no step for it")
			continue
		}
		r := NewRun("test", 0, a, c.books(), false)
		j := &Journal{}
		r.Advance(j)
		if r.Status == "waiting" {
			_ = r.Approve("Test controller", j)
		}
		got := keys(r.Findings, covered(a))
		want := strings.Join(c.want, ", ")
		if got == want {
			add(c.name, "pass", "")
		} else {
			add(c.name, "fail", fmt.Sprintf("expected %q, got %q", orNone(want), orNone(got)))
		}
	}
	if !a.Has("post") {
		add("Entries post once, only after a second person approves", "not covered", "This agent never writes to the books")
	} else {
		r := NewRun("test", 0, a, september(), true)
		j := &Journal{}
		r.Advance(j)
		early := len(j.Entries)
		selfErr := r.Approve(r.Preparer, j)
		for r.Status == "waiting" {
			if r.Approve("Test controller", j) != nil {
				break
			}
		}
		if r.Status == "crashed" {
			_ = r.Resume(j)
		}
		ok := early == 0 && selfErr != nil && r.Status == "done" && len(j.Entries) == len(r.Proposed)
		detail := ""
		if !ok {
			detail = fmt.Sprintf("posted before approval: %d, final status %s", early, r.Status)
		}
		status := "fail"
		if ok {
			status = "pass"
		}
		add("Entries post once, only after a second person approves", status, detail)
	}
	rep.OK = rep.Failed == 0
	return rep
}

func orNone(s string) string {
	if s == "" {
		return "nothing"
	}
	return s
}
