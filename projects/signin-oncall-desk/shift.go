package main

import (
	"errors"
	"fmt"
	"strings"
)

// Step is one thing the on-call engineer did: an action, or minutes waited.
type Step struct {
	Incident string `json:"incident,omitempty"`
	Action   string `json:"action,omitempty"`
	Wait     int    `json:"wait,omitempty"`
	Resolve  string `json:"resolve,omitempty"`
}

const (
	openedAt = 2*60 + 40 // 02:40 UTC
	maxSteps = 200
)

type applied struct {
	at         int
	action     string
	multiplier float64
}

type state struct {
	now      int // minutes since the view opened
	done     map[string][]applied
	resolved map[string]int
}

func clock(min int) string {
	t := ((openedAt+min)%1440 + 1440) % 1440
	return fmt.Sprintf("%02d:%02d", t/60, t%60)
}

func incident(id string) *Incident {
	for i := range Incidents {
		if Incidents[i].ID == id {
			return &Incidents[i]
		}
	}
	return nil
}

// series rebuilds the last six hours of one endpoint as of st.now. An action
// takes effect one minute after it is applied.
func series(in *Incident, st *state) []Minute {
	out := make([]Minute, history)
	for i := range out {
		t := st.now - history + 1 + i // minute this sample describes
		ratio := baseline
		if t > -in.Onset {
			mult := 1.0
			for _, a := range st.done[in.ID] {
				if t > a.at {
					mult = a.multiplier
				}
			}
			ratio = baseline + in.Ratio*mult
		}
		out[i] = Minute{Requests: in.RPM, Failed: int(float64(in.RPM)*ratio + 0.5)}
	}
	return out
}

func firedAtOpen(in *Incident) []Rule {
	return Firing(series(in, &state{}))
}

// recovered reports whether every rule that paged has its short window back under the threshold.
func recovered(in *Incident, st *state) bool {
	s := series(in, st)
	for _, r := range firedAtOpen(in) {
		if Burn(s, r.Short) > r.Burn {
			return false
		}
	}
	return true
}

func replay(steps []Step) (*state, error) {
	if len(steps) > maxSteps {
		return nil, errors.New("too many steps, start the shift again")
	}
	st := &state{done: map[string][]applied{}, resolved: map[string]int{}}
	for _, s := range steps {
		switch {
		case s.Wait != 0:
			if s.Wait < 0 || s.Wait > 60 {
				return nil, errors.New("wait must be 1 to 60 minutes")
			}
			st.now += s.Wait
		case s.Resolve != "":
			in := incident(s.Resolve)
			if in == nil || len(firedAtOpen(in)) == 0 {
				return nil, errors.New("there is no page to resolve")
			}
			if !recovered(in, st) {
				return nil, fmt.Errorf("cannot resolve %s %s: the error rate is still above the alert threshold", strings.ToUpper(in.Region), in.Endpoint)
			}
			st.resolved[in.ID] = st.now
		default:
			in := incident(s.Incident)
			if in == nil {
				return nil, errors.New("unknown incident")
			}
			mult, ok := in.Effect[s.Action]
			if !ok {
				return nil, errors.New("that action does not apply here")
			}
			// A fix stays in place whatever is tried afterwards.
			for _, a := range st.done[in.ID] {
				if a.action == in.Fix {
					mult = a.multiplier
				}
			}
			st.done[in.ID] = append(st.done[in.ID], applied{st.now, s.Action, mult})
		}
	}
	return st, nil
}

func label(action string) string {
	for _, a := range Actions {
		if a.ID == action {
			return a.Label
		}
	}
	return action
}

type Window struct {
	Rule      string  `json:"rule"`
	LongMin   int     `json:"longMinutes"`
	ShortMin  int     `json:"shortMinutes"`
	Long      float64 `json:"long"`
	Short     float64 `json:"short"`
	Threshold float64 `json:"threshold"`
}

type Card struct {
	ID          string    `json:"id"`
	Region      string    `json:"region"`
	Endpoint    string    `json:"endpoint"`
	Status      string    `json:"status"` // paging, recovering, recovered, resolved, watching
	Since       string    `json:"since"`
	Windows     []Window  `json:"windows"`
	Failed      int       `json:"failedRequests"`
	BudgetUsed  float64   `json:"budgetUsedPercent"`
	Chart       []float64 `json:"chart"` // percent failing, last 6h in 5 minute buckets
	Causes      []Share   `json:"causes"`
	Tenants     []Share   `json:"tenants"`
	Changes     []string  `json:"changes"`
	History     []string  `json:"history"`
	CanResolve  bool      `json:"canResolve"`
	Postmortem  string    `json:"postmortem,omitempty"`
	firstPaging int
}

type View struct {
	Now     string `json:"now"`
	Cards   []Card `json:"cards"`
	Handoff string `json:"handoff"`
}

func impact(in *Incident, st *state) (failed int, budget float64) {
	// Count from onset, not only the six hours kept in the series.
	for t := -in.Onset + 1; t <= st.now; t++ {
		mult := 1.0
		for _, a := range st.done[in.ID] {
			if t > a.at {
				mult = a.multiplier
			}
		}
		failed += int(float64(in.RPM)*(baseline+in.Ratio*mult) + 0.5)
	}
	return failed, float64(failed) / (float64(in.RPM) * monthMins * budgetRate) * 100
}

func card(in *Incident, st *state) Card {
	s := series(in, st)
	c := Card{
		ID: in.ID, Region: in.Region, Endpoint: in.Endpoint, Since: clock(-in.Onset),
		Causes: in.Causes, Tenants: in.Tenants, Changes: in.Changes, History: []string{},
	}
	for _, r := range Rules {
		c.Windows = append(c.Windows, Window{r.Name, r.Long, r.Short, Burn(s, r.Long), Burn(s, r.Short), r.Burn})
	}
	c.Failed, c.BudgetUsed = impact(in, st)
	for i := 0; i < history; i += 5 {
		req, bad := 0, 0
		for _, m := range s[i : i+5] {
			req += m.Requests
			bad += m.Failed
		}
		c.Chart = append(c.Chart, float64(bad)/float64(req)*100)
	}
	for _, a := range st.done[in.ID] {
		c.History = append(c.History, fmt.Sprintf("%s %s. %s", clock(a.at), label(a.action), in.Why[a.action]))
	}
	paged := len(firedAtOpen(in)) > 0
	at, isResolved := st.resolved[in.ID]
	switch {
	case !paged:
		c.Status = "watching"
	case isResolved:
		c.Status = "resolved"
		c.Postmortem = postmortem(in, st, at, c)
	case recovered(in, st):
		c.Status, c.CanResolve = "recovered", true
	case len(st.done[in.ID]) > 0 && st.done[in.ID][len(st.done[in.ID])-1].multiplier < 0.1:
		c.Status = "recovering"
	default:
		c.Status = "paging"
	}
	return c
}

func postmortem(in *Incident, st *state, at int, c Card) string {
	var b strings.Builder
	fmt.Fprintf(&b, "Blameless review: %s sign-ins failing on %s\n\n", strings.ToUpper(in.Region), in.Endpoint)
	fmt.Fprintf(&b, "Impact: %d failed requests, %.1f%% of the 30 day error budget.\n", c.Failed, c.BudgetUsed)
	fmt.Fprintf(&b, "Cause: %s\n\nTimeline (UTC)\n%s errors started\n", in.Finding, clock(-in.Onset))
	for _, line := range c.History {
		b.WriteString(line + "\n")
	}
	fmt.Fprintf(&b, "%s resolved\n\nFollow-up: %s\n", clock(at), in.FollowUp)
	return b.String()
}

func handoff(st *state, cards []Card) string {
	var open, closed, watch []string
	for _, c := range cards {
		name := fmt.Sprintf("%s %s", strings.ToUpper(c.Region), c.Endpoint)
		last := "nothing tried yet"
		if h := st.done[c.ID]; len(h) > 0 {
			last = "last tried: " + strings.ToLower(label(h[len(h)-1].action))
		}
		switch c.Status {
		case "resolved":
			closed = append(closed, fmt.Sprintf("- %s: resolved %s. Follow-up: %s", name, clock(st.resolved[c.ID]), incident(c.ID).FollowUp))
		case "recovered":
			open = append(open, fmt.Sprintf("- %s: recovered, not yet closed (%s). Confirm and resolve.", name, last))
		case "recovering":
			open = append(open, fmt.Sprintf("- %s: fix applied, error rate falling (%s). Watch until the alert clears.", name, last))
		case "paging":
			open = append(open, fmt.Sprintf("- %s: STILL PAGING since %s (%s).", name, c.Since, last))
		default:
			watch = append(watch, fmt.Sprintf("- %s: short spike that did not page. No action.", name))
		}
	}
	section := func(title string, lines []string) string {
		if len(lines) == 0 {
			lines = []string{"- none"}
		}
		return title + "\n" + strings.Join(lines, "\n") + "\n"
	}
	return fmt.Sprintf("Handoff to the EMEA shift, %s UTC\n\n%s\n%s\n%s", clock(st.now),
		section("Needs you", open), section("Closed this shift", closed), section("Watching", watch))
}

// Build replays the steps and returns what the desk shows.
func Build(steps []Step) (View, error) {
	st, err := replay(steps)
	if err != nil {
		return View{}, err
	}
	v := View{Now: clock(st.now)}
	for i := range Incidents {
		v.Cards = append(v.Cards, card(&Incidents[i], st))
	}
	v.Handoff = handoff(st, v.Cards)
	return v, nil
}
