package cp

import "fmt"

const (
	MaxErrPermille = 10
	MaxP99Ms       = 250
)

type Check struct {
	Name   string `json:"name"`
	Value  string `json:"value"`
	Limit  string `json:"limit"`
	Passed bool   `json:"passed"`
}

type Freight struct {
	ID          string             `json:"id"`
	App         string             `json:"app"`
	Config      string             `json:"config"`
	ErrPermille int                `json:"-"`
	P99         int                `json:"-"`
	Checks      map[string][]Check `json:"checks"`
	History     []string           `json:"history"`
}

type Stage struct {
	Name     string `json:"name"`
	Current  string `json:"current"`
	Previous string `json:"previous"`
}

func seedRelease() ([]*Stage, []*Freight) {
	f := []*Freight{
		{ID: "fr-099", App: "api v2.7.2", Config: "rev 40", ErrPermille: 2, P99: 120, Checks: map[string][]Check{}},
		{ID: "fr-100", App: "api v2.8.0", Config: "rev 41", ErrPermille: 4, P99: 140, Checks: map[string][]Check{}},
		{ID: "fr-101", App: "api v2.9.0", Config: "rev 42 (new index defaults)", ErrPermille: 41, P99: 380, Checks: map[string][]Check{}},
	}
	for _, s := range []string{"pre-prod", "prod"} {
		f[0].Checks[s] = runChecks(f[0])
		f[0].History = append(f[0].History, "promoted to "+s)
	}
	return []*Stage{{Name: "pre-prod", Current: "fr-099"}, {Name: "prod", Current: "fr-099"}}, f
}

func runChecks(f *Freight) []Check {
	return []Check{
		{"error rate", fmt.Sprintf("%.1f%%", float64(f.ErrPermille)/10), fmt.Sprintf("<= %.1f%%", float64(MaxErrPermille)/10), f.ErrPermille <= MaxErrPermille},
		{"p99 latency", fmt.Sprintf("%d ms", f.P99), fmt.Sprintf("<= %d ms", MaxP99Ms), f.P99 <= MaxP99Ms},
	}
}

func Passed(cs []Check) bool {
	if len(cs) == 0 {
		return false
	}
	for _, c := range cs {
		if !c.Passed {
			return false
		}
	}
	return true
}

func (w *World) freight(id string) *Freight {
	for _, f := range w.Freights {
		if f.ID == id {
			return f
		}
	}
	return nil
}

// Promote moves freight to a stage. Prod accepts only freight whose pre-prod checks passed while it was
// the pre-prod freight; pre-prod promotion runs the checks (the soak) and records the result either way.
func (w *World) Promote(freight, stage string) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	f, s := w.freight(freight), w.stage(stage)
	if f == nil || s == nil {
		return fmt.Errorf("unknown freight or stage")
	}
	if s.Current == f.ID {
		return fmt.Errorf("%s is already running %s", stage, f.ID)
	}
	if stage == "prod" && !Passed(f.Checks["pre-prod"]) {
		if len(f.Checks["pre-prod"]) == 0 {
			return fmt.Errorf("blocked: %s has never been through pre-prod", f.ID)
		}
		return fmt.Errorf("blocked: %s failed its pre-prod checks", f.ID)
	}
	s.Previous, s.Current = s.Current, f.ID
	if stage == "pre-prod" {
		f.Checks["pre-prod"] = runChecks(f)
	} else {
		f.Checks["prod"] = runChecks(f)
	}
	f.History = append(f.History, "promoted to "+stage)
	for _, c := range w.Clusters {
		if c.Env == stage {
			c.Freight = f.ID
		}
	}
	w.log("release", "promote", fmt.Sprintf("%s (%s, %s) to %s", f.ID, f.App, f.Config, stage))
	if stage == "pre-prod" && !Passed(f.Checks["pre-prod"]) {
		w.log("release", "checks.failed", f.ID+" failed pre-prod soak")
	}
	return nil
}

// Rollback puts a stage back on the freight it ran before the last promotion.
func (w *World) Rollback(stage string) error {
	w.mu.Lock()
	defer w.mu.Unlock()
	s := w.stage(stage)
	if s == nil || s.Previous == "" {
		return fmt.Errorf("nothing to roll back to on %s", stage)
	}
	bad := s.Current
	s.Current, s.Previous = s.Previous, ""
	for _, c := range w.Clusters {
		if c.Env == stage {
			c.Freight = s.Current
		}
	}
	w.log("release", "rollback", fmt.Sprintf("%s: %s back to %s", stage, bad, s.Current))
	return nil
}
