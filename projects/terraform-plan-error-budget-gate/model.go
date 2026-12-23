package main

import (
	"errors"
	"fmt"
	"math"
	"sort"
	"strings"
	"sync"
)

type Service struct {
	Name     string  `json:"name"`
	Does     string  `json:"does"`
	Tier     int     `json:"tier"`
	SLO      float64 `json:"slo"`
	Used     float64 `json:"usedMinutes"`
	Owner    string  `json:"owner"`
	Runbook  bool    `json:"runbook"`
	Alerts   bool    `json:"alerts"`
	Rollback bool    `json:"rollback"`
}

// Budget is the minutes of full outage the SLO allows in 30 days.
func (s Service) Budget() float64     { return (1 - s.SLO/100) * 30 * 24 * 60 }
func (s Service) BudgetLeft() float64 { return math.Max(0, 1-s.Used/s.Budget()) }

type Release struct {
	ID        string    `json:"id"`
	Service   string    `json:"service"`
	Title     string    `json:"title"`
	By        string    `json:"by"`
	LeadHours float64   `json:"leadHours"`
	Plan      string    `json:"plan"`
	Corrected string    `json:"corrected,omitempty"`
	Status    string    `json:"status"` // waiting, held, ready, released, rolled back
	Verdict   *Verdict  `json:"verdict,omitempty"`
	Steps     []Step    `json:"steps,omitempty"`
	Cost      *Exposure `json:"exposure,omitempty"`
	// errors per 100 requests of the new version at each canary step
	rates []float64
}

type Step struct {
	Traffic int     `json:"traffic"`
	Errors  float64 `json:"errorPercent"`
	Burn    float64 `json:"burnRate"`
	OK      bool    `json:"ok"`
}

type Exposure struct {
	Gated   float64 `json:"gatedMinutes"`
	Ungated float64 `json:"ungatedMinutes"`
}

type Incident struct {
	ID       string   `json:"id"`
	Release  string   `json:"release"`
	Service  string   `json:"service"`
	Timeline []string `json:"timeline"`
	Cause    string   `json:"cause"`
	Action   string   `json:"action"`
	Owner    string   `json:"owner"`
	Open     bool     `json:"open"`
}

type Delivery struct {
	Releases       int     `json:"releases30d"`
	PerDay         float64 `json:"perDay"`
	LeadHours      float64 `json:"medianLeadHours"`
	FailurePercent float64 `json:"changeFailurePercent"`
	RestoreMinutes float64 `json:"medianRestoreMinutes"`
}

type past struct{ lead, restore float64 }

type Board struct {
	mu        sync.Mutex
	Services  []*Service
	Releases  []*Release
	Incidents []*Incident
	history   []past // restore > 0 marks a failed change
}

// FastBurn is the usual page-now threshold for a 1h window on a 30 day SLO.
const FastBurn = 14.4

// Steps held by the canary, and the minutes a manual rollback takes without it.
var traffic = []int{5, 25, 50, 100}

const (
	stepMinutes   = 5.0
	manualMinutes = 45.0
)

func (b *Board) service(name string) *Service {
	for _, s := range b.Services {
		if s.Name == name {
			return s
		}
	}
	return nil
}

func (b *Board) release(id string) (*Release, error) {
	for _, r := range b.Releases {
		if r.ID == id {
			return r, nil
		}
	}
	return nil, errors.New("no such release")
}

func (b *Board) Check(id, plan string) error {
	r, err := b.release(id)
	if err != nil {
		return err
	}
	if r.Status == "released" || r.Status == "rolled back" {
		return errors.New("this release has already finished")
	}
	p, err := ParsePlan([]byte(plan))
	if err != nil {
		return err
	}
	v := Review(p, *b.service(r.Service))
	r.Plan, r.Verdict = plan, &v
	r.Status = "ready"
	if v.Decision == "hold" {
		r.Status = "held"
	}
	return nil
}

// Roll runs the release. A step whose burn rate passes FastBurn rolls it back.
func (b *Board) Roll(id string) error {
	r, err := b.release(id)
	if err != nil {
		return err
	}
	if r.Status != "ready" {
		return errors.New("check the plan first; only a release that is not held can roll out")
	}
	s := b.service(r.Service)
	steps := traffic
	if r.Verdict.Decision == "ship" {
		steps = traffic[len(traffic)-1:]
	}
	allowed := 1 - s.SLO/100
	var used float64
	for i, t := range steps {
		rate := r.rates[len(r.rates)-len(steps)+i]
		burn := rate / 100 / allowed
		ok := burn < FastBurn
		r.Steps = append(r.Steps, Step{t, rate, math.Round(burn*10) / 10, ok})
		cost := stepMinutes * float64(t) / 100 * rate / 100
		used += cost
		if !ok {
			r.Status = "rolled back"
			r.Cost = &Exposure{round2(used), round2(manualMinutes * rate / 100)}
			b.history = append(b.history, past{r.LeadHours, stepMinutes})
			b.Incidents = append(b.Incidents, &Incident{
				ID: fmt.Sprintf("INC-%d", 31+len(b.Incidents)), Release: r.ID, Service: s.Name, Open: true,
				Timeline: []string{
					fmt.Sprintf("00:00  %s starts to release %q at %d%% of traffic", r.By, r.Title, steps[0]),
					fmt.Sprintf("%02d:00  errors reach %.1f%% at %d%% of traffic, burn rate %.0fx (limit %.1fx)", i*int(stepMinutes), rate, t, burn, FastBurn),
					fmt.Sprintf("%02d:00  rolled back automatically; %s paged", (i+1)*int(stepMinutes), s.Owner),
				},
			})
			break
		}
	}
	s.Used += used
	if r.Status == "ready" {
		r.Status = "released"
		b.history = append(b.history, past{lead: r.LeadHours})
	}
	return nil
}

func (b *Board) CloseIncident(id, cause, action, owner string) error {
	for _, in := range b.Incidents {
		if in.ID != id {
			continue
		}
		cause, action, owner = strings.TrimSpace(cause), strings.TrimSpace(action), strings.TrimSpace(owner)
		if cause == "" || action == "" || owner == "" {
			return errors.New("a review needs a cause, a follow-up action and an owner before it can close")
		}
		in.Cause, in.Action, in.Owner, in.Open = cause, action, owner, false
		return nil
	}
	return errors.New("no such incident")
}

func (b *Board) Delivery() Delivery {
	var leads, restores []float64
	for _, h := range b.history {
		leads = append(leads, h.lead)
		if h.restore > 0 {
			restores = append(restores, h.restore)
		}
	}
	n := len(b.history)
	return Delivery{
		Releases: n, PerDay: round2(float64(n) / 30), LeadHours: median(leads),
		FailurePercent: round2(100 * float64(len(restores)) / float64(n)), RestoreMinutes: median(restores),
	}
}

func median(v []float64) float64 {
	if len(v) == 0 {
		return 0
	}
	s := append([]float64(nil), v...)
	sort.Float64s(s)
	return (s[(len(s)-1)/2] + s[len(s)/2]) / 2
}

func round2(f float64) float64 { return math.Round(f*100) / 100 }
