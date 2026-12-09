// Package correlate ranks recorded changes as the cause of a degradation that began at a known minute.
package correlate

import (
	"math"
	"sort"

	"rolloutgate/internal/sim"
)

// maxLag is how long before onset a change of each kind can plausibly show effect.
var maxLag = map[string]int{"gitops_sync": 45, "scale": 60, "infra_event": 20, "config_merge": 48 * 60}

// kindPrior: a sync reaches pods at once, a merged config needs a sync first, a scale event is usually a reaction.
var kindPrior = map[string]float64{"gitops_sync": 1, "infra_event": 1, "config_merge": 0.9, "scale": 0.8}

type Candidate struct {
	sim.Event
	Lag     int     `json:"lag"`
	Lagfit  float64 `json:"lagFit"`
	Svcfit  float64 `json:"serviceFit"`
	Scope   string  `json:"scope"`
	Score   float64 `json:"score"`
	Verdict string  `json:"verdict"`
	Why     string  `json:"why"`
}

// Threshold is the lowest score that is blamed.
const Threshold = 0.6

func round(x float64) float64 { return math.Round(x*100) / 100 }

// Rank scores every event. An event after onset cannot be a cause. Lag fit is 1 at the onset and falls to 0 at the kind's maximum lag;
// service fit is 1 for the affected service; the product is weighted by how directly the kind of change reaches pods. When the degradation is limited to canary pods, a change scoped to all pods does not fit as well.
func Rank(events []sim.Event, service string, onset int, canaryOnly bool) []Candidate {
	var out []Candidate
	for _, e := range events {
		c := Candidate{Event: e, Lag: onset - e.Minute}
		switch {
		case e.Minute > onset+1:
			c.Verdict, c.Why = "not blamed", "happened after the degradation began"
		case c.Lag > maxLag[e.Kind]:
			c.Verdict, c.Why = "not blamed", "too long before onset for a "+e.Kind
		default:
			lag := c.Lag
			if lag < 0 {
				lag = 0
			}
			c.Lagfit = 1 - float64(lag)/float64(maxLag[e.Kind])
			if e.Service == service {
				c.Svcfit = 1
			}
			sc := 1.0
			if canaryOnly && e.Scope != "canary" {
				sc = 0.7
			}
			c.Score = round((0.45*c.Lagfit + 0.55*c.Svcfit) * sc * kindPrior[e.Kind])
			if c.Svcfit == 0 {
				c.Why = "different service"
			}
		}
		c.Scope = e.Scope
		out = append(out, c)
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].Score > out[j].Score })
	for i := range out {
		if out[i].Score >= Threshold && i == 0 {
			out[i].Verdict = "blamed"
			out[i].Why = "closest fit in time, service and scope"
		} else if out[i].Verdict == "" {
			out[i].Verdict = "not blamed"
			if out[i].Why == "" {
				out[i].Why = "lower fit than the top candidate"
			}
		}
	}
	return out
}

// Culprit returns the blamed event id, or "".
func Culprit(c []Candidate) string {
	if len(c) > 0 && c[0].Verdict == "blamed" {
		return c[0].ID
	}
	return ""
}
