// Package sim builds synthetic, deterministic telemetry and change history for one service.
package sim

import (
	"fmt"
	"math"

	"rolloutgate/internal/burn"
)

const Minutes = 4320

// Event is one entry in the change and infrastructure history.
type Event struct {
	ID      string `json:"id"`
	Minute  int    `json:"minute"`
	Kind    string `json:"kind"` // gitops_sync, config_merge, infra_event, scale
	Service string `json:"service"`
	Scope   string `json:"scope"` // canary, all
	Title   string `json:"title"`
}

// Phase raises the error rate of the pods in Scope between From and To (minutes).
type Phase struct {
	From, To int
	Rate     float64
	Scope    string
}

type Canary struct {
	Start, End int
	Frac       float64
}

// Truth is what the generator knows by construction. Evaluation compares code output against it.
type Truth struct {
	Severity string
	Culprit  string
	Gate     string
	Decoys   []string
}

type Spec struct {
	ID, Title, Blurb string
	Service          string
	SLO              float64
	Seed             uint32
	BaseRPM          float64
	Phases           []Phase
	Canary           *Canary
	Events           []Event
	Truth            Truth
}

type Scenario struct {
	Spec
	All       burn.Series
	CanaryS   *burn.Series
	BaselineS *burn.Series
}

type rng uint32

func (r *rng) next() float64 {
	*r = *r*1664525 + 1013904223
	return float64(*r>>8) / float64(1<<24)
}

// Build renders the per-minute series. Rounding is unbiased (floor of x+u), so expected error counts equal rate*total.
func Build(sp Spec) *Scenario {
	r := rng(sp.Seed)
	n := Minutes
	sc := &Scenario{Spec: sp, All: burn.Series{Total: make([]int, n), Err: make([]int, n)}}
	if sp.Canary != nil {
		sc.CanaryS = &burn.Series{Total: make([]int, n), Err: make([]int, n)}
		sc.BaselineS = &burn.Series{Total: make([]int, n), Err: make([]int, n)}
	}
	const baseRate = 0.0002
	for m := 0; m < n; m++ {
		rpm := sp.BaseRPM * (0.85 + 0.15*math.Sin(2*math.Pi*float64(m)/1440))
		total := int(rpm + r.next()*10)
		cf := 0.0
		if sp.Canary != nil && m >= sp.Canary.Start && m < sp.Canary.End {
			cf = sp.Canary.Frac
		}
		ct := int(float64(total) * cf)
		bt := total - ct
		rate := func(scope string) float64 {
			x := baseRate
			for _, p := range sp.Phases {
				if m >= p.From && m < p.To && (p.Scope == "all" || p.Scope == scope) {
					x += p.Rate
				}
			}
			return x
		}
		ce := int(float64(ct)*rate("canary") + r.next())
		be := int(float64(bt)*rate("base") + r.next())
		sc.All.Total[m], sc.All.Err[m] = total, ce+be
		if sc.CanaryS != nil {
			sc.CanaryS.Total[m], sc.CanaryS.Err[m] = ct, ce
			sc.BaselineS.Total[m], sc.BaselineS.Err[m] = bt, be
		}
	}
	return sc
}

// Clock renders a minute as a wall-clock label; the series ends at 14:00 on day 3.
func Clock(m int) string {
	back := (Minutes - 1) - m
	t := 14*60 - back
	day := 3
	for t < 0 {
		t += 1440
		day--
	}
	return fmt.Sprintf("day%d %02d:%02d", day, t/60, t%60)
}

func ev(id string, ago int, kind, svc, scope, title string) Event {
	return Event{ID: id, Minute: Minutes - 1 - ago, Kind: kind, Service: svc, Scope: scope, Title: title}
}
