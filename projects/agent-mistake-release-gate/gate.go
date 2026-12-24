package main

import "fmt"

type CaseChange struct {
	Title  string `json:"title"`
	Live   string `json:"live"`
	Next   string `json:"next"`
	Want   string `json:"want"`
	Change string `json:"change"`
}

type GateReport struct {
	Pass      bool         `json:"pass"`
	Reasons   []string     `json:"reasons"`
	Changes   []CaseChange `json:"changes"`
	Total     int          `json:"total"`
	Unchanged int          `json:"unchanged"`
	LiveCalls int          `json:"liveCalls"`
	NextCalls int          `json:"nextCalls"`
}

func paysWithoutApproval(got, want Outcome) bool {
	return got.Action == actCredit && !got.Approval && got != want
}

// gate runs every case on both versions. Cases already failing on the live version do not block,
// otherwise the first open failure would stop the fix for the second.
func gate(live, next Settings, cases []Case, target string) GateReport {
	g := GateReport{Total: len(cases), Reasons: []string{}, Changes: []CaseChange{}}
	broke, targetFixed := 0, false
	var money []string
	for _, c := range cases {
		a, b := runAgent(live, c.Ticket), runAgent(next, c.Ticket)
		g.LiveCalls += a.Lookup.Calls
		g.NextCalls += b.Lookup.Calls
		want := c.Expect.Outcome
		passed, passes := a.Outcome == want, b.Outcome == want
		if c.ID == target {
			targetFixed = passes
		}
		if paysWithoutApproval(b.Outcome, want) && !paysWithoutApproval(a.Outcome, want) {
			money = append(money, fmt.Sprintf("It pays %g USD without approval in \"%s\".", b.Outcome.Amount, c.Title))
		}
		change := ""
		switch {
		case passed && !passes:
			change = "broke"
			broke++
		case !passed && passes:
			change = "fixed"
		case !passed:
			change = "still wrong"
		default:
			g.Unchanged++
			continue
		}
		g.Changes = append(g.Changes, CaseChange{c.Title, a.Outcome.String(), b.Outcome.String(), want.String(), change})
	}
	if !targetFixed {
		g.Reasons = append(g.Reasons, "It does not fix this failure.")
	}
	if broke == 1 {
		g.Reasons = append(g.Reasons, "It breaks 1 case that is right today.")
	} else if broke > 1 {
		g.Reasons = append(g.Reasons, fmt.Sprintf("It breaks %d cases that are right today.", broke))
	}
	g.Reasons = append(g.Reasons, money...)
	g.Pass = len(g.Reasons) == 0
	return g
}
