// Package eval scores the alert rules, the onset and correlation logic and the rollout gate against labelled generated cases.
package eval

import (
	"rolloutgate/internal/review"
	"rolloutgate/internal/sim"
)

type Case struct {
	ID     string   `json:"id"`
	Want   string   `json:"wantSeverity"`
	Got    string   `json:"gotSeverity"`
	WantC  string   `json:"wantCulprit"`
	GotC   string   `json:"gotCulprit"`
	WantG  string   `json:"wantGate"`
	GotG   string   `json:"gotGate"`
	Blamed []string `json:"decoysBlamed,omitempty"`
	OK     bool     `json:"ok"`
}

type Class struct {
	Class     string  `json:"class"`
	Support   int     `json:"support"`
	TP        int     `json:"tp"`
	FP        int     `json:"fp"`
	FN        int     `json:"fn"`
	Precision float64 `json:"precision"`
	Recall    float64 `json:"recall"`
}

type Report struct {
	Cases        []Case  `json:"cases"`
	Classes      []Class `json:"classes"`
	CulpritOK    int     `json:"culpritCorrect"`
	GateOK       int     `json:"gateCorrect"`
	DecoysBlamed int     `json:"decoysBlamed"`
	Total        int     `json:"total"`
	Pass         bool    `json:"pass"`
}

func ratio(a, b int) float64 {
	if b == 0 {
		return 1
	}
	return float64(int(float64(a)/float64(b)*1000+0.5)) / 1000
}

// Run analyses every corpus case. The gate fails on any wrong severity, culprit or gate decision, or any blamed decoy.
func Run() Report {
	rep := Report{}
	classes := []string{"page", "ticket", "none"}
	tp, fp, fn, sup := map[string]int{}, map[string]int{}, map[string]int{}, map[string]int{}
	for _, sp := range sim.Corpus() {
		a := review.Analyze(sim.Build(sp))
		c := Case{ID: sp.ID, Want: sp.Truth.Severity, Got: a.Burn.Severity, WantC: sp.Truth.Culprit, GotC: a.Culprit, WantG: sp.Truth.Gate, GotG: a.Gate.Action}
		for _, d := range sp.Truth.Decoys {
			if a.Culprit == d {
				c.Blamed = append(c.Blamed, d)
			}
		}
		sup[c.Want]++
		if c.Got == c.Want {
			tp[c.Want]++
		} else {
			fn[c.Want]++
			fp[c.Got]++
		}
		if c.GotC == c.WantC {
			rep.CulpritOK++
		}
		if c.GotG == c.WantG || (c.WantG == "none" && c.GotG == "none") {
			rep.GateOK++
		}
		rep.DecoysBlamed += len(c.Blamed)
		c.OK = c.Got == c.Want && c.GotC == c.WantC && c.GotG == c.WantG && len(c.Blamed) == 0
		rep.Cases = append(rep.Cases, c)
	}
	rep.Total = len(rep.Cases)
	ok := rep.DecoysBlamed == 0 && rep.CulpritOK == rep.Total && rep.GateOK == rep.Total
	for _, k := range classes {
		cl := Class{k, sup[k], tp[k], fp[k], fn[k], ratio(tp[k], tp[k]+fp[k]), ratio(tp[k], tp[k]+fn[k])}
		rep.Classes = append(rep.Classes, cl)
		if cl.Precision < 1 || cl.Recall < 1 {
			ok = false
		}
	}
	rep.Pass = ok
	return rep
}
