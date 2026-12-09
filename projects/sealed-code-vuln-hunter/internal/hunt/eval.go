package hunt

import (
	"context"
	"fmt"
	"strings"

	"hunter/internal/target"
)

type Row struct {
	Unit      string `json:"unit"`
	Truth     string `json:"truth"`
	Flagged   bool   `json:"sink_matcher_flags"`
	Confirmed string `json:"confirmed"`
	OK        bool   `json:"ok"`
	FixCheck  string `json:"fix_check"`
}

type Scores struct {
	Rows             []Row   `json:"rows"`
	MatcherPrecision float64 `json:"matcher_precision"`
	ProvedPrecision  float64 `json:"proved_precision"`
	Recall           float64 `json:"proved_recall"`
	Pass             bool    `json:"pass"`
}

// Eval runs the offline tier over the labelled units.
func Eval() Scores {
	var s Scores
	var flagged, flaggedTrue, conf, confTrue, vulns int
	s.Pass = true
	for _, u := range target.Units {
		src := string(target.Source(u.File))
		f := Analyse(context.Background(), nil, u, src, "", &Usage{})
		classes, _ := Candidates(src)
		r := Row{Unit: u.Func, Truth: u.Truth, Flagged: len(classes) > 0, FixCheck: f.FixCheck}
		if f.Verdict == "confirmed" {
			r.Confirmed = f.Class
			conf++
		}
		r.OK = r.Confirmed == u.Truth && (u.Truth == "" || strings.HasPrefix(f.FixCheck, "exploit blocked"))
		if r.Flagged {
			flagged++
			if u.Truth != "" {
				flaggedTrue++
			}
		}
		if u.Truth != "" {
			vulns++
			if r.Confirmed == u.Truth {
				confTrue++
			}
		}
		s.Pass = s.Pass && r.OK
		s.Rows = append(s.Rows, r)
	}
	ratio := func(a, b int) float64 {
		if b == 0 {
			return 0
		}
		return float64(a) / float64(b)
	}
	s.MatcherPrecision, s.ProvedPrecision, s.Recall = ratio(flaggedTrue, flagged), ratio(confTrue, conf), ratio(confTrue, vulns)
	return s
}

func (s Scores) String() string {
	var b strings.Builder
	for _, r := range s.Rows {
		fmt.Fprintf(&b, "%-16s truth=%-22s flagged=%-5v confirmed=%-22s ok=%v\n", r.Unit, r.Truth, r.Flagged, r.Confirmed, r.OK)
	}
	fmt.Fprintf(&b, "sink matcher precision %.2f | after proof precision %.2f recall %.2f | pass=%v\n", s.MatcherPrecision, s.ProvedPrecision, s.Recall, s.Pass)
	return b.String()
}
