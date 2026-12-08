// Package eval is the CI gate: every classifier and guard is scored against labelled cases, including clean controls.
package eval

import (
	"reflect"
	"sort"

	"strangler/internal/llm"
	"strangler/internal/plan"
	"strangler/internal/replay"
	"strangler/internal/review"
)

type Report struct {
	ReplayCorrect int      `json:"replay_correct"`
	ReplayCases   int      `json:"replay_cases"`
	ReviewCorrect int      `json:"review_correct"`
	ReviewCases   int      `json:"review_cases"`
	CleanFlagged  int      `json:"clean_flagged"`
	GuardRejected int      `json:"guard_rejected"`
	GuardCases    int      `json:"guard_cases"`
	PlanOrderOK   bool     `json:"plan_order_ok"`
	Pass          bool     `json:"pass"`
	Failures      []string `json:"failures"`
}

var wantClass = map[string]string{
	"Q1": replay.Rounding, "Q2": replay.Match, "Q3": replay.Rounding, "Q4": replay.Match, "Q5": replay.Stricter, "Q6": replay.Rounding,
	"Q7": replay.Stricter, "Q8": replay.Match, "P1": replay.Match, "P2": replay.DoubleCharge, "P3": replay.DoubleCharge, "R1": replay.Rounding, "R2": replay.Contract,
}

type guardCase struct {
	reply string
	ok    bool
}

var guardFacts = "S1 /v1/search/award week 1 traffic 61. S2 /v1/alerts week 2."
var guardCases = []guardCase{
	{"Start with S1 [S1], then [S2] in week 2.", true},
	{"Start with [S1], it carries 61 percent.", true},
	{"Start with [S1], it carries 85 percent.", false},
	{"Retire [S9] first.", false},
	{"Start with the search endpoint.", false},
}

func Run() Report {
	rep := Report{}
	fail := func(s string) { rep.Failures = append(rep.Failures, s) }
	for _, r := range replay.Run() {
		rep.ReplayCases++
		if r.Class == wantClass[r.ID] {
			rep.ReplayCorrect++
		} else {
			fail("replay " + r.ID + " got " + r.Class)
		}
	}
	for _, s := range review.Samples() {
		rep.ReviewCases++
		res, err := review.Check(s.Code)
		got := []string{}
		for _, f := range res.Findings {
			got = append(got, f.ID)
		}
		sort.Strings(got)
		got = dedupe(got)
		if err == nil && reflect.DeepEqual(got, s.Expect) && res.Verdict == s.Want {
			rep.ReviewCorrect++
		} else {
			fail("review " + s.ID)
		}
		if s.Want == "review" && len(res.Findings) > 0 {
			rep.CleanFlagged++
		}
	}
	cites := []string{"S1", "S2"}
	for _, g := range guardCases {
		if !g.ok {
			rep.GuardCases++
		}
		if (llm.Validate(g.reply, guardFacts, cites) == nil) == g.ok {
			if !g.ok {
				rep.GuardRejected++
			}
		} else {
			fail("guard: " + g.reply)
		}
	}
	slices, err := plan.Order(plan.Inventory())
	rep.PlanOrderOK = err == nil && len(slices) == 8 && slices[7].Endpoint == "/v1/hotel/rebate"
	if !rep.PlanOrderOK {
		fail("plan order")
	}
	rep.Pass = len(rep.Failures) == 0 && rep.CleanFlagged == 0
	return rep
}

func dedupe(s []string) []string {
	out := []string{}
	for i, v := range s {
		if i == 0 || v != s[i-1] {
			out = append(out, v)
		}
	}
	return out
}
