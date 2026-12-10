// Package sim generates deterministic probe streams for a made-up fiber network and runs the controller over them.
package sim

import (
	"math"

	"linkdrain/internal/ctl"
)

type Site struct {
	ID   string `json:"id"`
	Name string `json:"name"`
	X    int    `json:"x"`
	Y    int    `json:"y"`
}

func Sites() []Site {
	return []Site{
		{"LAX", "Los Angeles", 80, 190}, {"NYC", "New York", 250, 130}, {"LON", "London", 430, 70},
		{"FRA", "Frankfurt", 540, 130}, {"SIN", "Singapore", 560, 290}, {"TYO", "Tokyo", 330, 300},
		{"SAO", "Sao Paulo", 290, 230},
	}
}

func Links() []ctl.Link {
	return []ctl.Link{
		{ID: "LAX-NYC", A: "LAX", B: "NYC", Operator: "contributor-a", BaseMs: 62, CapGbps: 100, LoadGbps: 35},
		{ID: "NYC-LON", A: "NYC", B: "LON", Operator: "contributor-b", BaseMs: 68, CapGbps: 100, LoadGbps: 30},
		{ID: "NYC-FRA", A: "NYC", B: "FRA", Operator: "contributor-c", BaseMs: 81, CapGbps: 100, LoadGbps: 25},
		{ID: "LON-FRA", A: "LON", B: "FRA", Operator: "contributor-a", BaseMs: 11, CapGbps: 100, LoadGbps: 20},
		{ID: "FRA-SIN", A: "FRA", B: "SIN", Operator: "contributor-d", BaseMs: 154, CapGbps: 40, LoadGbps: 18},
		{ID: "SIN-TYO", A: "SIN", B: "TYO", Operator: "contributor-b", BaseMs: 69, CapGbps: 40, LoadGbps: 14},
		{ID: "TYO-LAX", A: "TYO", B: "LAX", Operator: "contributor-c", BaseMs: 99, CapGbps: 100, LoadGbps: 30},
		{ID: "TYO-LAX-2", A: "TYO", B: "LAX", Operator: "contributor-d", BaseMs: 118, CapGbps: 100, LoadGbps: 25},
		{ID: "NYC-SAO", A: "NYC", B: "SAO", Operator: "contributor-d", BaseMs: 112, CapGbps: 40, LoadGbps: 12},
	}
}

type Fault struct {
	Link    string
	From    int
	To      int
	AddMs   float64
	LossPct float64
}

type Scenario struct {
	ID     string  `json:"id"`
	Title  string  `json:"title"`
	Story  string  `json:"story"`
	Expect string  `json:"expect"`
	Focus  string  `json:"focus"`
	Ticks  int     `json:"ticks"`
	Faults []Fault `json:"-"`
	// Want is the ordered list of controller actions on the focus link; the eval compares against it.
	Want []string `json:"-"`
}

func Scenarios() []Scenario {
	return []Scenario{
		{ID: "degrade", Title: "1. A fiber link gets slow", Focus: "NYC-LON", Ticks: 22,
			Story:  "New York to London picks up 40 ms and starts losing packets. Nothing is down, so nothing would have alerted on 'link down'.",
			Expect: "Drain after three bad probes, check the detour first, restore after it proves healthy.",
			Faults: []Fault{{"NYC-LON", 4, 11, 40, 2.4}},
			Want:   []string{"watch", "drain", "probe", "restore"}},
		{ID: "blip", Title: "2. One bad probe", Focus: "LAX-NYC", Ticks: 10,
			Story:  "A single probe on Los Angeles to New York comes back slow.",
			Expect: "Watch it, then dismiss it. Moving traffic for one sample causes more harm than the sample.",
			Faults: []Fault{{"LAX-NYC", 4, 4, 55, 0}},
			Want:   []string{"watch", "dismiss"}},
		{ID: "flap", Title: "3. A link that flaps", Focus: "TYO-LAX", Ticks: 40,
			Story:  "Tokyo to Los Angeles recovers just long enough to look healthy, then fails again.",
			Expect: "Fail it on probation and double the wait, so traffic does not bounce with it.",
			Faults: []Fault{{"TYO-LAX", 3, 8, 60, 3}, {"TYO-LAX", 15, 17, 60, 3}},
			Want:   []string{"watch", "drain", "probe", "redrain", "probe", "restore"}},
		{ID: "only-path", Title: "4. The only way in", Focus: "NYC-SAO", Ticks: 20,
			Story:  "The single link to Sao Paulo degrades. Draining it would cut the site off.",
			Expect: "Refuse to drain, keep carrying traffic on the slow link and page a person.",
			Faults: []Fault{{"NYC-SAO", 4, 12, 70, 4}},
			Want:   []string{"watch", "page", "recover"}},
		{ID: "overload", Title: "5. A second failure with no room left", Focus: "TYO-LAX-2", Ticks: 44,
			Story:  "Tokyo to Los Angeles fails and its traffic moves to the second Pacific link. Then the second link degrades too.",
			Expect: "Refuse the second drain while the only detour would overload other links. Drain it once the first link is back.",
			Faults: []Fault{{"TYO-LAX", 3, 16, 60, 3}, {"TYO-LAX-2", 9, 32, 50, 2}},
			Want:   []string{"watch", "page", "drain", "probe", "restore"}},
	}
}

func Find(id string) (Scenario, bool) {
	for _, s := range Scenarios() {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}

// Probes is the sample for every link at one tick: baseline plus small fixed jitter plus any active fault.
func Probes(s Scenario, tick int) map[string]ctl.Sample {
	out := map[string]ctl.Sample{}
	for i, l := range Links() {
		p := ctl.Sample{Ms: l.BaseMs + float64((tick*7+i*3)%5)*0.3}
		for _, f := range s.Faults {
			if f.Link == l.ID && tick >= f.From && tick <= f.To {
				p.Ms += f.AddMs
				p.LossPct = f.LossPct
			}
		}
		p.Ms = math.Round(p.Ms*10) / 10
		out[l.ID] = p
	}
	return out
}

type Frame struct {
	Tick   int                   `json:"tick"`
	Probes map[string]ctl.Sample `json:"probes"`
	States map[string]ctl.State  `json:"states"`
	Loads  map[string]float64    `json:"loads"`
	Events []ctl.Event           `json:"events"`
}

type Run struct {
	Scenario Scenario    `json:"scenario"`
	Policy   ctl.Policy  `json:"policy"`
	Links    []ctl.Link  `json:"links"`
	Sites    []Site      `json:"sites"`
	Frames   []Frame     `json:"frames"`
	Audit    []ctl.Event `json:"audit"`
	// BadMs counts probe rounds in which live traffic crossed a degraded link, with the controller and without it.
	BadWithController int `json:"bad_rounds_with_controller"`
	BadWithout        int `json:"bad_rounds_without"`
}

func Simulate(s Scenario) Run {
	c := ctl.New(ctl.DefaultPolicy(), Links())
	r := Run{Scenario: s, Policy: c.Policy, Links: c.Links, Sites: Sites()}
	for t := 1; t <= s.Ticks; t++ {
		p := Probes(s, t)
		for _, l := range c.Links {
			if !c.Bad(l, p[l.ID]) {
				continue
			}
			r.BadWithout++
			if st := c.State(l.ID); st != ctl.Drained && st != ctl.Probation {
				r.BadWithController++
			}
		}
		n := len(c.Audit)
		c.Step(t, p)
		f := Frame{Tick: t, Probes: p, States: map[string]ctl.State{}, Loads: c.Loads(), Events: append([]ctl.Event{}, c.Audit[n:]...)}
		for _, l := range c.Links {
			f.States[l.ID] = c.State(l.ID)
		}
		r.Frames = append(r.Frames, f)
	}
	r.Audit = c.Audit
	return r
}

type Check struct {
	Name   string `json:"name"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
}

// Eval runs every scenario and checks the actions on the focus link, plus the invariants that must hold on every tick.
func Eval() []Check {
	var out []Check
	for _, s := range Scenarios() {
		r := Simulate(s)
		var got []string
		for _, e := range r.Audit {
			if e.Link == s.Focus {
				got = append(got, e.Action)
			}
		}
		out = append(out, Check{s.ID + ": actions", equal(got, s.Want), join(got)})
		peak := 0.0
		for _, f := range r.Frames {
			for _, l := range r.Links {
				peak = math.Max(peak, f.Loads[l.ID]/l.CapGbps)
			}
		}
		out = append(out, Check{s.ID + ": no link pushed past ceiling", peak <= r.Policy.MaxUtil, ""})
		out = append(out, Check{s.ID + ": audit chain intact", ctl.VerifyChain(r.Audit) == -1, ""})
	}
	return out
}

func equal(a, b []string) bool { return join(a) == join(b) }

func join(a []string) string {
	s := ""
	for i, x := range a {
		if i > 0 {
			s += " > "
		}
		s += x
	}
	return s
}
