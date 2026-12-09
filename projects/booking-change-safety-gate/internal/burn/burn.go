// Package burn evaluates multi-window, multi-burn-rate SLO alerts over per-minute request counts.
package burn

import "math"

// Series holds per-minute totals and errors; index = minutes since the series start.
type Series struct {
	Total []int `json:"-"`
	Err   []int `json:"-"`
}

// Rule fires when the burn rate over both the long and the short window reaches Rate.
type Rule struct {
	Name     string  `json:"name"`
	Severity string  `json:"severity"`
	Rate     float64 `json:"rate"`
	Long     int     `json:"longMin"`
	Short    int     `json:"shortMin"`
}

// Rules are the workbook defaults for a 30-day SLO: fast burn pages, slow burn tickets.
var Rules = []Rule{
	{"fast burn", "page", 14.4, 60, 5},
	{"medium burn", "page", 6, 360, 30},
	{"slow burn", "ticket", 1, 4320, 360},
}

// Ratio is errors/total over the trailing n minutes ending at minute end (inclusive).
func (s Series) Ratio(end, n int) float64 {
	lo := end - n + 1
	if lo < 0 {
		lo = 0
	}
	var t, e int
	for i := lo; i <= end; i++ {
		t += s.Total[i]
		e += s.Err[i]
	}
	if t == 0 {
		return 0
	}
	return float64(e) / float64(t)
}

// Rate converts an error ratio to a burn rate for the given SLO target (e.g. 0.999).
func Rate(ratio, slo float64) float64 { return ratio / (1 - slo) }

type RuleResult struct {
	Rule
	LongBurn  float64 `json:"longBurn"`
	ShortBurn float64 `json:"shortBurn"`
	Fires     bool    `json:"fires"`
}

type Result struct {
	Rules    []RuleResult `json:"rules"`
	Severity string       `json:"severity"`
	Fired    string       `json:"fired"`
	// BudgetPct is the share of the 30-day error budget spent in the last 3 days.
	BudgetPct float64 `json:"budgetPct"`
}

func round(x float64, d int) float64 { p := math.Pow(10, float64(d)); return math.Round(x*p) / p }

// Evaluate checks every rule at minute end. A window shorter than the data is truncated, so a rule needs history to fire.
func Evaluate(s Series, slo float64, end int) Result {
	res := Result{Severity: "none"}
	for _, r := range Rules {
		lb := Rate(s.Ratio(end, r.Long), slo)
		sb := Rate(s.Ratio(end, r.Short), slo)
		rr := RuleResult{Rule: r, LongBurn: round(lb, 2), ShortBurn: round(sb, 2), Fires: lb >= r.Rate && sb >= r.Rate}
		res.Rules = append(res.Rules, rr)
		if rr.Fires && (res.Severity == "none" || (res.Severity == "ticket" && r.Severity == "page")) {
			res.Severity, res.Fired = r.Severity, r.Name
		}
	}
	// 3 days of a 30-day window is 10% of the budget at 1x burn.
	res.BudgetPct = round(Rate(s.Ratio(end, 4320), slo)*10, 1)
	return res
}

// Onset returns the first minute of the current degradation, or -1. The baseline is the first day of data.
// A breach is a trailing-30-minute error ratio above max(0.1%, 3x baseline); the onset is then the first minute, up to 30 before
// the breach, from which two consecutive minutes each exceed 2.5 times that threshold.
func Onset(s Series, end int) int {
	base := s.Ratio(1439, 1440)
	thr := math.Max(0.001, 3*base)
	hit := -1
	for t := 1440; t <= end; t++ {
		if s.Ratio(t, 30) > thr {
			hit = t
			break
		}
	}
	if hit < 0 {
		return -1
	}
	bad := func(m int) bool {
		return m <= end && s.Total[m] > 0 && float64(s.Err[m])/float64(s.Total[m]) > 2.5*thr
	}
	from := hit - 30
	if from < 1440 {
		from = 1440
	}
	for m := from; m <= hit; m++ {
		if bad(m) && bad(m+1) {
			return m
		}
	}
	return hit
}
