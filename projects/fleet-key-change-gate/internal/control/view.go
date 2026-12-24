package control

import (
	"context"
	"encoding/json"
	"log"
	"net/http"
	"slices"
	"sort"
	"time"

	"fleetgate/internal/ledger"
	"fleetgate/internal/roster"
	"fleetgate/internal/wire"
)

type Service struct {
	Name   string `json:"name"`
	OK     bool   `json:"ok"`
	Detail string `json:"detail"`
	MS     int64  `json:"ms"`
}

// probe asks each service what a cluster health check would ask.
func (c *Control) probe(ctx context.Context, promOK bool) []Service {
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	timed := func(f func() bool) (bool, int64) { t := time.Now(); ok := f(); return ok, time.Since(t).Milliseconds() }
	client := c.probeClient()
	web, webMS := timed(func() bool {
		req, _ := http.NewRequestWithContext(ctx, "GET", c.publicURL+"/healthz", nil)
		res, err := client.Do(req)
		if err != nil {
			return false
		}
		res.Body.Close()
		return res.StatusCode == 200
	})
	var r wire.Ready
	ready, readyMS := timed(func() bool { return c.getJSON(ctx, c.privateURL+"/readyz", &r) == nil })
	up, upMS := timed(func() bool {
		s, err := c.prom.query(ctx, `up{job="gateway"}`)
		return err == nil && len(s) == 1 && s[0].Value == 1
	})
	return []Service{
		{"Gateway, HTTPS", web, "answers GET /healthz over TLS", webMS},
		{"Evidence store", ready && r.Store, "takes a write", readyMS},
		{"Settings service", ready && r.Settings, "can hand out keys", readyMS},
		{"Prometheus", promOK, "answers queries", upMS},
		{"Scrape of the gateway", up, "up = 1", upMS},
	}
}

type viewKey struct {
	ID          string `json:"id"`
	New         bool   `json:"new"`
	LastUsedAgo *int64 `json:"last_used_ago_ms"`
}

type viewSensor struct {
	Name     string    `json:"name"`
	Customer string    `json:"customer"`
	Note     string    `json:"note,omitempty"`
	Sending  bool      `json:"sending"`
	Touched  bool      `json:"touched"`
	SaysOf   string    `json:"says"`
	Gateway  string    `json:"gateway_says"`
	Spool    int       `json:"spool_percent"`
	Delay    int64     `json:"delay_ms"`
	Keys     []viewKey `json:"keys"`
	UsesNew  bool      `json:"uses_new"`
	Received int64     `json:"received"`
	Late     int64     `json:"late"`
	Lost     int64     `json:"lost"`
	Missing  int64     `json:"missing"`
	CheckIn  int64     `json:"check_in_ms"`
	CanWake  bool      `json:"can_wake"`
	Manual   bool      `json:"manual"`
}

type viewLock struct {
	Holder string `json:"holder"`
	Left   int64  `json:"left_ms"`
}

type viewStrip struct {
	Sending int   `json:"sending"`
	Total   int   `json:"total"`
	DelayMS int64 `json:"delay_ms"`
	Open    int   `json:"gaps_open"`
}

// viewGap puts the three logs of one sensor into one line of the ledger.
type viewGap struct {
	Sensor      string      `json:"sensor"`
	Customer    string      `json:"customer"`
	State       string      `json:"state"`
	Logs        []string    `json:"logs"`
	From        time.Time   `json:"from"`
	ClosedAt    time.Time   `json:"closed_at,omitzero"`
	LateRecords int64       `json:"late_records"`
	LostRecords int64       `json:"lost_records"`
	Lost        []LostRange `json:"lost"`
}

type fleetView struct {
	Now          time.Time       `json:"now"`
	Phase        string          `json:"phase"`
	Lock         *viewLock       `json:"lock"`
	Strip        viewStrip       `json:"strip"`
	Services     []Service       `json:"services"`
	Alerts       []Alert         `json:"alerts"`
	Sensors      []viewSensor    `json:"sensors"`
	Ledger       []viewGap       `json:"ledger"`
	Run          *Run            `json:"run"`
	Last         map[string]*Run `json:"last"`
	Refusal      *viewRefusal    `json:"refusal"`
	HasRecord    bool            `json:"has_record"`
	History      []Point         `json:"history"`
	Processes    []Process       `json:"processes"`
	FleetSince   time.Time       `json:"fleet_since"`
	FleetWhy     string          `json:"fleet_why"`
	StoppedUntil time.Time       `json:"stopped_until,omitzero"`
	CodesLeft    int             `json:"codes_left"`
	FIPSEnabled  bool            `json:"fips_enabled"`
	FIPSVersion  string          `json:"fips_version"`
	Fresh        bool            `json:"fresh"`
	IdleMS       int64           `json:"idle_ms"`
}

type viewRefusal struct {
	Sentence string        `json:"sentence"`
	Sensors  []viewBlocked `json:"sensors"`
}

type viewBlocked struct {
	Sensor   string `json:"sensor"`
	Customer string `json:"customer"`
	Reason   string `json:"reason"`
}

var notes = map[roster.Kind]string{
	roster.Sleeper:    "On a ferry. Its link is up for ten seconds every four minutes.",
	roster.Manual:     "Old software. It cannot take a new key by itself.",
	roster.SmallSpool: "Very small disk. It can hold about twelve seconds of evidence.",
	roster.WrongClock: "Its clock is 95 seconds fast.",
}

// render builds the state for all visitors once a second. The caller holds the mutex.
func (c *Control) render() []byte {
	now := time.Now()
	v := fleetView{Now: now.UTC(), Phase: c.phase, Services: c.services, Alerts: c.alerts, Run: c.run, Last: c.last, HasRecord: c.record != nil,
		History: c.history, FleetSince: c.fleetSince.UTC(), FleetWhy: c.fleetWhy, CodesLeft: len(c.codesLeft), FIPSEnabled: c.gw.FIPSEnabled,
		FIPSVersion: c.gw.FIPSVersion, Sensors: []viewSensor{}, Ledger: []viewGap{}, IdleMS: c.cfg.Idle.Milliseconds(), Fresh: c.freshRoster()}
	if v.Alerts == nil {
		v.Alerts = []Alert{}
	}
	if v.History == nil {
		v.History = []Point{}
	}
	if now.Before(c.stoppedUntil) {
		v.StoppedUntil = c.stoppedUntil.UTC()
	}
	if c.lock != nil {
		v.Lock = &viewLock{visitorName(c.lock.number), max(0, c.cfg.Idle-now.Sub(c.lock.last)).Milliseconds()}
	}
	v.Processes = []Process{c.gateway.info(), c.fleet.info(), c.prometheus.info(), {Name: "control and page", MB: rss("self"), Running: true}}

	kinds := map[string]roster.Sensor{}
	for _, s := range roster.All() {
		kinds[s.Name] = s
	}
	var delays []int64
	customers := map[string]string{}
	for _, s := range c.gw.Sensors {
		t, r := c.truth[s.Name], kinds[s.Name]
		customers[s.Name] = s.Customer
		x := viewSensor{Name: s.Name, Customer: s.Customer, Note: notes[r.Kind], Touched: !r.Partner, Sending: sending(s, now), SaysOf: t.State,
			Received: s.Received, Late: s.Late, Lost: s.Lost, Missing: s.Missing, Keys: []viewKey{}, CheckIn: r.CheckIn.Milliseconds(), Manual: r.Kind == roster.Manual,
			CanWake: r.Kind == roster.Sleeper && !t.KeptAwake}
		if t.SpoolLimit > 0 {
			x.Spool = int(100 * t.SpoolBytes / t.SpoolLimit)
		}
		x.Delay = s.DelayMS + now.Sub(c.gw.Now).Milliseconds()
		delays = append(delays, x.Delay)
		switch {
		case s.LastReject != "":
			x.Gateway = "refused: " + s.LastReject
		case x.Sending:
			x.Gateway = "accepted"
		default:
			x.Gateway = "nothing heard"
		}
		for _, k := range s.Keys {
			key := viewKey{ID: k.ID, New: k.ID != r.KeyID}
			if !k.LastUsed.IsZero() {
				ago := max(0, now.Sub(k.LastUsed).Milliseconds())
				key.LastUsedAgo = &ago
				x.UsesNew = x.UsesNew || key.New
			}
			x.Keys = append(x.Keys, key)
		}
		if x.Sending {
			v.Strip.Sending++
		}
		v.Sensors = append(v.Sensors, x)
	}
	v.Strip.Total = len(kinds)
	v.Strip.DelayMS = p95(delays)

	lines := map[string]*viewGap{}
	var order []string
	for _, g := range c.gw.Gaps {
		// Logs of one sensor that broke off together are one line; a later gap is a new one.
		k := g.Sensor + g.OpenedAt.Format(time.RFC3339)
		l := lines[k]
		if l == nil {
			l = &viewGap{Sensor: g.Sensor, Customer: customers[g.Sensor], State: g.State, From: g.FromTime, Lost: []LostRange{}}
			lines[k] = l
			order = append(order, k)
		}
		if !g.Closed() {
			v.Strip.Open++
		}
		if rankGap(g.State) > rankGap(l.State) {
			l.State = g.State
		}
		if g.FromTime.Before(l.From) {
			l.From = g.FromTime
		}
		if g.ClosedAt.After(l.ClosedAt) {
			l.ClosedAt = g.ClosedAt
		}
		l.Logs = append(l.Logs, g.Stream)
		l.LateRecords += g.LateRecords
		l.LostRecords += g.LostRecords
		for _, x := range g.Lost {
			l.Lost = append(l.Lost, LostRange{g.Sensor, l.Customer, g.Stream, x.To - x.From + 1, x.FromTime, x.ToTime, x.From, x.To})
		}
	}
	for _, k := range order {
		l := lines[k]
		if rankGap(l.State) >= 2 {
			l.ClosedAt = time.Time{}
		}
		slices.Sort(l.Logs)
		sort.Slice(l.Lost, func(i, j int) bool { return l.Lost[i].Stream < l.Lost[j].Stream })
		v.Ledger = append(v.Ledger, *l)
	}
	sort.SliceStable(v.Ledger, func(i, j int) bool {
		a, b := v.Ledger[i], v.Ledger[j]
		if a.LostRecords > 0 != (b.LostRecords > 0) {
			return a.LostRecords > 0
		}
		return rankGap(a.State) > rankGap(b.State)
	})
	if c.refusal != nil {
		v.Refusal = &viewRefusal{c.refusal.Sentence, []viewBlocked{}}
		seen := map[string]bool{}
		for _, f := range c.refusal.Findings {
			for _, s := range f.Sensors {
				if !seen[s.Sensor] {
					seen[s.Sensor] = true
					v.Refusal.Sensors = append(v.Refusal.Sensors, viewBlocked{s.Sensor, s.Customer, s.Reason})
				}
			}
		}
	}
	b, err := json.Marshal(v)
	if err != nil {
		log.Print("control: view: ", err)
	}
	return b
}

func rankGap(state string) int {
	return slices.Index([]string{ledger.LateComplete, ledger.WithLoss, ledger.Draining, ledger.Open}, state)
}
