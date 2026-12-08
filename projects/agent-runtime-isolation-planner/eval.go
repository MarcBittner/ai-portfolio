package main

import (
	"fmt"
	"sort"
)

type EvalRow struct {
	ID        string   `json:"id"`
	Expected  string   `json:"expected"`
	Got       string   `json:"got"`
	OK        bool     `json:"ok"`
	Under     bool     `json:"under_isolated"`
	MissFlags []string `json:"missing_flags"`
	Known     string   `json:"known_gap,omitempty"`
}

type ClassStat struct {
	Class     string  `json:"class"`
	N         int     `json:"n"`
	Correct   int     `json:"correct"`
	Precision float64 `json:"precision"`
	Recall    float64 `json:"recall"`
}

type EvalReport struct {
	Rows       []EvalRow   `json:"rows"`
	Classes    []ClassStat `json:"classes"`
	Accuracy   float64     `json:"accuracy"`
	UnderCount int         `json:"under_isolated"`
	KnownGaps  int         `json:"known_gaps"`
	Gate       bool        `json:"gate_pass"`
	GateRule   string      `json:"gate_rule"`
}

func tierNum(n string) int {
	for k, v := range tierName {
		if v == n {
			return k
		}
	}
	return 0
}

// RunEval scores the static decision on the labelled set. The gate fails on
// any under-isolation or any expected flag the scan missed.
func RunEval() EvalReport {
	rep := EvalReport{GateRule: "pass only if every labelled agent without a listed known gap lands on its expected tier and every expected flag is found"}
	tp, fp, fn := map[string]int{}, map[string]int{}, map[string]int{}
	n := map[string]int{}
	correct := 0
	bad := 0
	for _, s := range samples {
		a := Analyze(s.Dockerfile, s.Source)
		got := tierName[a.Floor]
		row := EvalRow{ID: s.ID, Expected: s.Expect, Got: got, OK: got == s.Expect, Under: a.Floor < tierNum(s.Expect), MissFlags: []string{}, Known: s.Known}
		have := map[string]bool{}
		for _, id := range flagIDs(a) {
			have[id] = true
		}
		for _, id := range s.ExpectFlag {
			if !have[id] {
				row.MissFlags = append(row.MissFlags, id)
			}
		}
		n[s.Expect]++
		if row.OK {
			correct++
			tp[s.Expect]++
		} else {
			fn[s.Expect]++
			fp[got]++
		}
		if s.Known != "" {
			rep.KnownGaps++
		} else {
			if row.Under {
				rep.UnderCount++
			}
			if row.Under || len(row.MissFlags) > 0 || !row.OK {
				bad++
			}
		}
		rep.Rows = append(rep.Rows, row)
	}
	for _, c := range []string{"gvisor", "firecracker", "reject"} {
		st := ClassStat{Class: c, N: n[c], Correct: tp[c]}
		if tp[c]+fp[c] > 0 {
			st.Precision = float64(tp[c]) / float64(tp[c]+fp[c])
		}
		if tp[c]+fn[c] > 0 {
			st.Recall = float64(tp[c]) / float64(tp[c]+fn[c])
		}
		rep.Classes = append(rep.Classes, st)
	}
	sort.SliceStable(rep.Rows, func(i, j int) bool { return !rep.Rows[i].OK && rep.Rows[j].OK })
	rep.Accuracy = float64(correct) / float64(len(samples))
	rep.Gate = bad == 0
	return rep
}

func (r EvalReport) String() string {
	s := fmt.Sprintf("accuracy %.3f  under-isolated %d  known gaps %d  gate pass=%v\n", r.Accuracy, r.UnderCount, r.KnownGaps, r.Gate)
	for _, c := range r.Classes {
		s += fmt.Sprintf("  %-12s n=%d precision=%.2f recall=%.2f\n", c.Class, c.N, c.Precision, c.Recall)
	}
	return s
}
