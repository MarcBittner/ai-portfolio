package advisor

import (
	"fmt"
	"sort"
)

type Ranked struct {
	Option  Option  `json:"option"`
	Score   float64 `json:"score"`
	Rank    int     `json:"rank"`
	Drift   []Drift `json:"drift"`
	Blocked bool    `json:"blocked"`
}

type Drift struct {
	Field    string `json:"field"`
	Value    string `json:"value"`
	Severity string `json:"severity"`
	Why      string `json:"why"`
}

type Flip struct {
	Criterion string `json:"criterion"`
	Weight    int    `json:"weight"`
	Winner    string `json:"winner"`
}

type Analysis struct {
	Ranking     []Ranked `json:"ranking"`
	Margin      float64  `json:"margin"`
	Flips       []Flip   `json:"flips"`
	Tests       []string `json:"tests"`
	Rollout     []string `json:"rollout"`
	WeightTotal int      `json:"weightTotal"`
}

func fieldValue(s Stack, f string) string {
	switch f {
	case "language":
		return s.Language
	case "api":
		return s.API
	case "messaging":
		return s.Messaging
	case "auth":
		return s.Auth
	case "deploy":
		return s.Deploy
	case "phiAudit":
		return fmt.Sprint(s.PHIAudit)
	case "contractTests":
		return fmt.Sprint(s.Contract)
	}
	return ""
}

func DriftOf(s Stack) []Drift {
	out := []Drift{}
	for _, st := range Standards {
		v := fieldValue(s, st.Field)
		ok := false
		for _, a := range st.Allowed {
			if a == v {
				ok = true
			}
		}
		if !ok {
			out = append(out, Drift{st.Field, v, st.Severity, st.Why})
		}
	}
	return out
}

func rawScore(o Option, w map[string]int) float64 {
	var num, den float64
	for _, c := range Criteria {
		num += float64(w[c.ID] * o.Scores[c.ID])
		den += float64(w[c.ID] * 5)
	}
	if den == 0 {
		return 0
	}
	return 100 * num / den
}

func winner(opts []Option, w map[string]int) string {
	best, id := -1.0, ""
	for _, o := range opts {
		if s := rawScore(o, w); s > best+1e-9 {
			best, id = s, o.ID
		}
	}
	return id
}

func ValidateWeights(w map[string]int) error {
	total := 0
	for _, c := range Criteria {
		v, ok := w[c.ID]
		if !ok || v < 0 || v > 5 {
			return fmt.Errorf("weight for %q must be 0 to 5", c.ID)
		}
		total += v
	}
	if total == 0 {
		return fmt.Errorf("at least one criterion needs a weight above 0")
	}
	return nil
}

func Analyse(sc Scenario, w map[string]int) Analysis {
	a := Analysis{Flips: []Flip{}}
	for _, v := range w {
		a.WeightTotal += v
	}
	for _, o := range sc.Options {
		d := DriftOf(o.Stack)
		r := Ranked{Option: o, Score: round1(rawScore(o, w)), Drift: d}
		for _, x := range d {
			if x.Severity == "block" {
				r.Blocked = true
			}
		}
		a.Ranking = append(a.Ranking, r)
	}
	sort.SliceStable(a.Ranking, func(i, j int) bool { return a.Ranking[i].Score > a.Ranking[j].Score })
	for i := range a.Ranking {
		a.Ranking[i].Rank = i + 1
	}
	if len(a.Ranking) > 1 {
		a.Margin = round1(a.Ranking[0].Score - a.Ranking[1].Score)
	}
	base := winner(sc.Options, w)
	for _, c := range Criteria {
		for _, v := range []int{0, 5} {
			if w[c.ID] == v {
				continue
			}
			alt := map[string]int{}
			for k, x := range w {
				alt[k] = x
			}
			alt[c.ID] = v
			if ValidateWeights(alt) != nil {
				continue
			}
			if win := winner(sc.Options, alt); win != base {
				a.Flips = append(a.Flips, Flip{c.ID, v, win})
				break
			}
		}
	}
	return a
}

func PlanFor(o Option) (tests, rollout []string) {
	tests = []string{"Unit tests for every rule or transform, run on each commit"}
	if o.Stack.Contract {
		tests = append(tests, "Consumer contract tests against the OpenAPI document before release")
	} else {
		tests = append(tests, "ADD contract tests: consumers are unprotected today")
	}
	if o.Stack.PHIAudit {
		tests = append(tests, "Test that each member-data read writes an audit-log entry")
	} else {
		tests = append(tests, "ADD audit-log integration before any member data flows")
	}
	if o.Stack.Messaging == "SQS" {
		tests = append(tests, "Idempotency test: the same message delivered twice changes state once")
	}
	rollout = []string{"Ship behind a flag, off", "Shadow mode: compare new and old results on live traffic, no effect", "Blue-green cutover for one health plan", "Widen plan by plan; rollback is the previous blue-green slot"}
	if o.Stack.Deploy != "container+blue-green" {
		rollout = append([]string{"ADD a container build and blue-green pipeline first"}, rollout...)
	}
	return
}

func round1(f float64) float64 { return float64(int(f*10+0.5)) / 10 }
