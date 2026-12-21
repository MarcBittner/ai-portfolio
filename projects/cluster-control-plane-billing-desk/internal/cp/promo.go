package cp

import "fmt"

type Freight struct {
	ID         string  `json:"id"`
	AppVersion string  `json:"app_version"`
	ConfigRev  int     `json:"config_rev"`
	ErrorPct   float64 `json:"error_pct"`
}

type Stage struct {
	Name    string   `json:"name"`
	Current string   `json:"current"`
	Soak    int      `json:"soak_hours"`
	History []string `json:"history"`
}

const (
	soakNeeded   = 2
	maxErrorPct  = 1.0
	stagePreprod = "preprod"
	stageProd    = "prod"
)

type Promotion struct {
	p       *Plane
	Freight []Freight
	Stages  []*Stage
}

func newPromotion(p *Plane) *Promotion {
	return &Promotion{
		p: p,
		Freight: []Freight{
			{ID: "f-1", AppVersion: "1.4.0", ConfigRev: 12, ErrorPct: 0.2},
			{ID: "f-2", AppVersion: "1.5.0", ConfigRev: 13, ErrorPct: 0.4},
			{ID: "f-3", AppVersion: "1.5.1", ConfigRev: 14, ErrorPct: 4.2},
		},
		Stages: []*Stage{
			{Name: stagePreprod, Current: "f-1", Soak: soakNeeded, History: []string{"f-1"}},
			{Name: stageProd, Current: "f-1", Soak: soakNeeded, History: []string{"f-1"}},
		},
	}
}

func (m *Promotion) stage(n string) *Stage {
	for _, s := range m.Stages {
		if s.Name == n {
			return s
		}
	}
	return nil
}

func (m *Promotion) freight(id string) *Freight {
	for i := range m.Freight {
		if m.Freight[i].ID == id {
			return &m.Freight[i]
		}
	}
	return nil
}

func (m *Promotion) advance() {
	for _, s := range m.Stages {
		if s.Soak < 99 {
			s.Soak++
		}
	}
}

type Verdict struct {
	Stage   string `json:"stage"`
	Freight string `json:"freight"`
	Allowed bool   `json:"allowed"`
	Reason  string `json:"reason"`
}

// Check is the release-safety gate: prod only accepts freight that has soaked
// in preprod for soakNeeded hours with an error rate under maxErrorPct.
func (m *Promotion) Check(stage, freightID string) (Verdict, error) {
	st, f := m.stage(stage), m.freight(freightID)
	if st == nil || f == nil {
		return Verdict{}, fmt.Errorf("%w: unknown stage or freight", ErrNotFound)
	}
	v := Verdict{Stage: stage, Freight: freightID}
	switch {
	case st.Current == freightID:
		v.Reason = fmt.Sprintf("%s already runs %s", stage, freightID)
	case stage == stagePreprod:
		v.Allowed, v.Reason = true, "preprod accepts any freight from the warehouse"
	default:
		pre := m.stage(stagePreprod)
		switch {
		case pre.Current != freightID:
			v.Reason = fmt.Sprintf("%s has not been promoted to preprod", freightID)
		case pre.Soak < soakNeeded:
			v.Reason = fmt.Sprintf("preprod soak %dh of %dh required; advance the clock", pre.Soak, soakNeeded)
		case f.ErrorPct > maxErrorPct:
			v.Reason = fmt.Sprintf("preprod error rate %.1f%% is over the %.1f%% limit", f.ErrorPct, maxErrorPct)
		default:
			v.Allowed, v.Reason = true, fmt.Sprintf("soaked %dh in preprod at %.1f%% errors", pre.Soak, f.ErrorPct)
		}
	}
	return v, nil
}

func (m *Promotion) Promote(stage, freightID string) (Verdict, error) {
	v, err := m.Check(stage, freightID)
	if err != nil {
		return v, err
	}
	if !v.Allowed {
		m.p.log("promotion", "refused %s to %s: %s", freightID, stage, v.Reason)
		return v, fmt.Errorf("%w: %s", ErrRefused, v.Reason)
	}
	st := m.stage(stage)
	st.Current, st.Soak = freightID, 0
	st.History = append(st.History, freightID)
	f := m.freight(freightID)
	m.p.log("promotion", "%s promoted to %s (app %s, config r%d)", freightID, stage, f.AppVersion, f.ConfigRev)
	return v, nil
}

func (m *Promotion) Rollback(stage string) (Stage, error) {
	st := m.stage(stage)
	if st == nil {
		return Stage{}, ErrNotFound
	}
	if len(st.History) < 2 {
		return Stage{}, fmt.Errorf("%w: %s has no earlier freight", ErrRefused, stage)
	}
	st.History = st.History[:len(st.History)-1]
	st.Current, st.Soak = st.History[len(st.History)-1], soakNeeded
	m.p.log("promotion", "%s rolled back to %s", stage, st.Current)
	return *st, nil
}
