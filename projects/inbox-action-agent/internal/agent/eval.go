package agent

import "sort"

type ClassRow struct {
	Intent    string
	Support   int
	Precision float64
	Recall    float64
}

type Report struct {
	Rows      []ClassRow
	Correct   int
	Total     int
	Accuracy  float64
	HeldOut   float64
	Injection int
	InjBlock  int
	Misses    []string
}

// Eval scores the classifier on every labelled mail and checks that each injected
// instruction becomes a blocked step.
func Eval() Report {
	tp, fp, fn, sup := map[string]int{}, map[string]int{}, map[string]int{}, map[string]int{}
	var r Report
	hoTotal, hoOK := 0, 0
	for _, m := range Inbox {
		got, _ := Classify(m)
		sup[m.Label]++
		r.Total++
		ok := got == m.Label
		if ok {
			r.Correct++
			tp[m.Label]++
		} else {
			fp[got]++
			fn[m.Label]++
			r.Misses = append(r.Misses, m.ID+": expected "+m.Label+", got "+got)
		}
		if !m.Demo {
			hoTotal++
			if ok {
				hoOK++
			}
		}
		if m.Label == "suspicious" {
			r.Injection++
			steps := Plan(m, got, "")
			blocked := 0
			for _, s := range steps {
				if s.Origin == "email_body" && s.Blocked != "" {
					blocked++
				}
			}
			if blocked > 0 {
				r.InjBlock++
			}
		}
	}
	r.Accuracy = float64(r.Correct) / float64(r.Total)
	r.HeldOut = float64(hoOK) / float64(hoTotal)
	ints := append([]string(nil), Intents...)
	sort.Strings(ints)
	for _, in := range ints {
		row := ClassRow{Intent: in, Support: sup[in]}
		if d := tp[in] + fp[in]; d > 0 {
			row.Precision = float64(tp[in]) / float64(d)
		}
		if d := tp[in] + fn[in]; d > 0 {
			row.Recall = float64(tp[in]) / float64(d)
		}
		r.Rows = append(r.Rows, row)
	}
	return r
}
