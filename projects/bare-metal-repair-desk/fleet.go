package main

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"sort"
	"strings"
	"time"
)

const (
	sloTarget     = 0.999
	windowMinutes = 30 * 24 * 60
	// Three or more servers in one rack with one fault is treated as a shared cause.
	sharedCauseCount = 3
	maxRepairsAtSite = 2
)

type Kind struct {
	Key, Title, Alert, Runbook, Action string
	Disruptive                         bool
	Steps                              []StepDef
}

type StepDef struct {
	Name    string
	Minutes int
}

var kinds = map[string]Kind{
	"bmc_hung": {"bmc_hung", "Management controller not answering", "BMCUnreachable", "bmc-unreachable", "Cold reset of the management controller", false,
		[]StepDef{{"reset the controller over the out-of-band network", 2}, {"wait for the Redfish API to answer", 3}, {"verify power and sensor readings", 1}}},
	"disk_failing": {"disk_failing", "Disk reallocating sectors", "DiskSmartFailing", "disk-failing", "Drain, swap the disk, rebuild", true,
		[]StepDef{{"mark the server out of the deploy pool", 1}, {"open a remote-hands ticket for the disk", 30}, {"rebuild the mirror and run a SMART self test", 25}}},
	"ecc_errors": {"ecc_errors", "Correctable memory errors climbing", "MemoryECCRising", "memory-ecc", "Reboot and run a memory test", true,
		[]StepDef{{"power cycle through the management controller", 4}, {"network boot the memory test", 18}, {"boot the installed OS and verify", 4}}},
	"nic_flap": {"nic_flap", "Network link flapping", "LinkFlapping", "link-flapping", "Reset the port and reload the driver", true,
		[]StepDef{{"reset the switch port", 1}, {"reload the network driver", 2}, {"watch the link for five minutes", 5}}},
	"deploy_stuck": {"deploy_stuck", "Operating system install stuck", "DeployStuck", "deploy-stuck", "Power cycle and network boot again", true,
		[]StepDef{{"power cycle through the management controller", 4}, {"network boot the installer again", 9}, {"verify first boot and SSH", 3}}},
}

type Server struct {
	ID     string `json:"id"`
	Site   string `json:"site"`
	Rack   string `json:"rack"`
	Rented bool   `json:"rented"`
}

type Span struct {
	Name    string `json:"name"`
	SpanID  string `json:"span_id"`
	Start   string `json:"start"`
	Minutes int    `json:"minutes"`
	OK      bool   `json:"ok"`
}

type Fault struct {
	Server   string    `json:"server"`
	Kind     string    `json:"kind"`
	Opened   time.Time `json:"opened"`
	Closed   time.Time `json:"closed,omitempty"`
	State    string    `json:"state"` // open, fixed, escalated
	Approved bool      `json:"approved"`
	TraceID  string    `json:"trace_id"`
	Spans    []Span    `json:"spans"`
	Log      []Event   `json:"log"`
	// A fault whose first repair fails its check.
	stubborn bool
}

type Event struct {
	At   string `json:"at"`
	Who  string `json:"who"`
	What string `json:"what"`
}

type Fleet struct {
	now     time.Time
	Servers map[string]*Server
	Faults  map[string]*Fault
	order   []string
	runs    map[string]int
	paged   map[string]bool
}

var sites = []struct{ Code, Name string }{{"sao", "São Paulo"}, {"dal", "Dallas"}, {"fra", "Frankfurt"}, {"tyo", "Tokyo"}}

func NewFleet() *Fleet {
	start := time.Date(2026, 3, 10, 14, 0, 0, 0, time.UTC)
	f := &Fleet{now: start, Servers: map[string]*Server{}, Faults: map[string]*Fault{}, runs: map[string]int{"fixed": 0, "escalated": 0}, paged: map[string]bool{}}
	for si, s := range sites {
		for rack := 1; rack <= 3; rack++ {
			for n := 1; n <= 8; n++ {
				id := fmt.Sprintf("%s-r%d-%02d", s.Code, rack, n)
				f.Servers[id] = &Server{ID: id, Site: s.Code, Rack: fmt.Sprintf("%s-r%d", s.Code, rack), Rented: (si+rack*3+n)%3 != 0}
			}
		}
	}
	add := func(id, kind string, rented bool, minutesAgo int, stubborn bool) {
		f.Servers[id].Rented = rented
		at := start.Add(-time.Duration(minutesAgo) * time.Minute)
		ft := &Fault{Server: id, Kind: kind, Opened: at, State: "open", TraceID: hexID(id+kind, 16), Spans: []Span{}, stubborn: stubborn}
		ft.Log = []Event{{clock(at), "monitoring", "alert " + kinds[kind].Alert + " fired"}}
		f.Faults[id] = ft
		f.order = append(f.order, id)
	}
	add("sao-r2-07", "ecc_errors", true, 11, false)
	add("sao-r1-03", "disk_failing", false, 42, false)
	add("sao-r3-05", "bmc_hung", true, 7, false)
	add("dal-r1-02", "deploy_stuck", false, 26, false)
	add("dal-r3-01", "disk_failing", false, 33, true)
	add("dal-r2-06", "bmc_hung", false, 15, false)
	add("fra-r3-02", "nic_flap", true, 6, false)
	add("fra-r3-04", "nic_flap", true, 5, false)
	add("fra-r3-07", "nic_flap", false, 4, false)
	add("tyo-r1-08", "deploy_stuck", false, 19, false)
	add("tyo-r2-03", "nic_flap", true, 9, false)
	return f
}

func hexID(seed string, n int) string {
	h := sha256.Sum256([]byte(seed))
	return hex.EncodeToString(h[:])[:n]
}

func clock(t time.Time) string { return t.Format("15:04") }

type Decision struct {
	Verdict string `json:"verdict"` // auto, approval, hold, person, done
	Reason  string `json:"reason"`
}

func (f *Fleet) sameRackSameFault(ft *Fault) int {
	rack := f.Servers[ft.Server].Rack
	n := 0
	for _, o := range f.Faults {
		if o.State == "open" && o.Kind == ft.Kind && f.Servers[o.Server].Rack == rack {
			n++
		}
	}
	return n
}

func (f *Fleet) Decide(ft *Fault) Decision {
	k, s := kinds[ft.Kind], f.Servers[ft.Server]
	switch ft.State {
	case "fixed":
		return Decision{"done", "Repaired and verified."}
	case "escalated":
		return Decision{"person", "The automated repair failed its check. It will not be retried; a person takes it."}
	}
	if n := f.sameRackSameFault(ft); n >= sharedCauseCount {
		return Decision{"hold", fmt.Sprintf("%d servers in rack %s show the same fault. The cause is probably shared (switch or power), so repairing servers one by one is stopped.", n, s.Rack)}
	}
	if k.Disruptive && s.Rented && !ft.Approved {
		return Decision{"approval", "A customer is renting this server and the repair interrupts it. Nobody else is on the machine to move the work to, so the customer picks the window."}
	}
	switch {
	case !k.Disruptive:
		return Decision{"auto", "The repair touches only the management controller. The running operating system is not interrupted."}
	case s.Rented:
		return Decision{"auto", "The customer approved a window."}
	}
	return Decision{"auto", "No customer is on this server."}
}

var errRefused = errors.New("refused")

func (f *Fleet) Approve(id string) error {
	ft := f.Faults[id]
	if ft == nil || f.Decide(ft).Verdict != "approval" {
		return fmt.Errorf("%w: %s is not waiting for customer approval", errRefused, id)
	}
	ft.Approved = true
	ft.Log = append(ft.Log, Event{clock(f.now), "on-call", "recorded the customer's approval for a repair window"})
	return nil
}

func (f *Fleet) runOne(ft *Fault, who string) {
	k := kinds[ft.Kind]
	at := f.now
	ft.Log = append(ft.Log, Event{clock(at), who, "started: " + k.Action})
	ok := true
	for i, st := range k.Steps {
		ok = !(ft.stubborn && i == len(k.Steps)-1)
		ft.Spans = append(ft.Spans, Span{st.Name, hexID(ft.TraceID+st.Name, 16), clock(at), st.Minutes, ok})
		at = at.Add(time.Duration(st.Minutes) * time.Minute)
	}
	if ok {
		ft.State, ft.Closed = "fixed", at
		ft.Log = append(ft.Log, Event{clock(at), "automation", "check passed, alert cleared"})
		f.runs["fixed"]++
		return
	}
	ft.State = "escalated"
	ft.Log = append(ft.Log, Event{clock(at), "automation", "check failed at \"" + k.Steps[len(k.Steps)-1].Name + "\", paged the on-call engineer"})
	f.runs["escalated"]++
}

// Repairs in one batch run side by side, so the clock moves by the longest.
func (f *Fleet) advance(started []*Fault) {
	latest := f.now
	for _, ft := range started {
		t := f.now
		for _, s := range ft.Spans {
			t = t.Add(time.Duration(s.Minutes) * time.Minute)
		}
		if t.After(latest) {
			latest = t
		}
	}
	f.now = latest
}

// Run repairs one server, or with an empty id every server the rules allow, at most maxRepairsAtSite per site.
func (f *Fleet) Run(id string) (ran []string, queued []string, err error) {
	var picked []*Fault
	if id != "" {
		ft := f.Faults[id]
		if ft == nil {
			return nil, nil, fmt.Errorf("%w: no fault on %s", errRefused, id)
		}
		if d := f.Decide(ft); d.Verdict != "auto" {
			return nil, nil, fmt.Errorf("%w: %s", errRefused, d.Reason)
		}
		picked = []*Fault{ft}
	} else {
		perSite := map[string]int{}
		for _, sid := range f.order {
			ft := f.Faults[sid]
			if f.Decide(ft).Verdict != "auto" {
				continue
			}
			site := f.Servers[sid].Site
			if perSite[site] >= maxRepairsAtSite {
				queued = append(queued, sid)
				continue
			}
			perSite[site]++
			picked = append(picked, ft)
		}
	}
	for _, ft := range picked {
		f.runOne(ft, "automation")
		ran = append(ran, ft.Server)
	}
	f.advance(picked)
	return ran, queued, nil
}

// PageNetwork opens the incident for a rack held for a shared cause.
func (f *Fleet) PageNetwork(rack string) error {
	var held []*Fault
	for _, sid := range f.order {
		ft := f.Faults[sid]
		if f.Servers[sid].Rack == rack && ft.State == "open" && f.Decide(ft).Verdict == "hold" {
			held = append(held, ft)
		}
	}
	if len(held) == 0 || f.paged[rack] {
		return fmt.Errorf("%w: no rack %s waiting for an incident", errRefused, rack)
	}
	f.paged[rack] = true
	for _, ft := range held {
		ft.Log = append(ft.Log, Event{clock(f.now), "on-call", "opened one incident for rack " + rack + " and paged the network engineer"})
	}
	return nil
}

func (f *Fleet) impactMinutes(ft *Fault) float64 {
	if !f.Servers[ft.Server].Rented {
		return 0
	}
	end := f.now
	if ft.State == "fixed" {
		end = ft.Closed
	}
	// A hung management controller does not interrupt the customer's workload.
	if ft.Kind == "bmc_hung" {
		return 0
	}
	return end.Sub(ft.Opened).Minutes()
}

type SiteBudget struct {
	Code      string  `json:"code"`
	Name      string  `json:"name"`
	Rented    int     `json:"rented"`
	Impact    float64 `json:"impact_minutes"`
	Allowed   float64 `json:"allowed_minutes"`
	UsedPct   float64 `json:"used_pct"`
	OpenCount int     `json:"open"`
}

// Minutes already spent this month before the scenario opens.
var spentBefore = map[string]float64{"sao": 210, "dal": 95, "fra": 540, "tyo": 160}

func (f *Fleet) Budgets() []SiteBudget {
	var out []SiteBudget
	for _, s := range sites {
		b := SiteBudget{Code: s.Code, Name: s.Name, Impact: spentBefore[s.Code]}
		for _, sv := range f.Servers {
			if sv.Site == s.Code && sv.Rented {
				b.Rented++
			}
		}
		for _, ft := range f.Faults {
			if f.Servers[ft.Server].Site != s.Code {
				continue
			}
			b.Impact += f.impactMinutes(ft)
			if ft.State != "fixed" {
				b.OpenCount++
			}
		}
		b.Allowed = float64(b.Rented*windowMinutes) * (1 - sloTarget)
		b.UsedPct = 100 * b.Impact / b.Allowed
		out = append(out, b)
	}
	return out
}

func (f *Fleet) Review(id string) (string, error) {
	ft := f.Faults[id]
	if ft == nil {
		return "", fmt.Errorf("%w: no fault on %s", errRefused, id)
	}
	k, s := kinds[ft.Kind], f.Servers[id]
	var b strings.Builder
	fmt.Fprintf(&b, "# Post-incident review (draft): %s on %s\n\n", k.Title, id)
	status := map[string]string{"open": "still open", "fixed": "resolved at " + clock(ft.Closed) + " UTC", "escalated": "escalated to a person"}[ft.State]
	fmt.Fprintf(&b, "Status: %s. Opened %s UTC. Trace %s.\n", status, clock(ft.Opened), ft.TraceID)
	fmt.Fprintf(&b, "Customer impact: %.0f server-minutes.\n\n## Timeline\n", f.impactMinutes(ft))
	for _, e := range ft.Log {
		fmt.Fprintf(&b, "- %s %s: %s\n", e.At, e.Who, e.What)
	}
	b.WriteString("\n## What we will change\n")
	var items []string
	switch {
	case ft.State == "escalated":
		items = append(items, "Add the failed check to runbook "+k.Runbook+" with the next manual step.", "Decide whether this repair should stay automatic for this hardware.")
	case f.sameRackSameFault(ft) >= sharedCauseCount || f.paged[s.Rack]:
		items = append(items, "Add a rack-level alert so one page replaces one per server.", "Check the top-of-rack switch logs for the minutes before the first alert.")
	case s.Rented && k.Disruptive:
		items = append(items, "Measure how long approval took and agree a default window with the customer.")
	default:
		items = append(items, "Watch for the same alert on this server for seven days before returning it to the pool.")
	}
	for _, it := range items {
		fmt.Fprintf(&b, "- [ ] %s\n", it)
	}
	b.WriteString("\n## What a person still has to write\n- Root cause. The timeline shows what happened, not why.\n")
	return b.String(), nil
}

func (f *Fleet) Metrics() string {
	var b strings.Builder
	b.WriteString("# HELP fleet_server_fault Open fault per server (1 while not repaired).\n# TYPE fleet_server_fault gauge\n")
	ids := append([]string(nil), f.order...)
	sort.Strings(ids)
	for _, id := range ids {
		ft, s := f.Faults[id], f.Servers[id]
		if ft.State != "fixed" {
			fmt.Fprintf(&b, "fleet_server_fault{server=%q,site=%q,rack=%q,alert=%q,rented=\"%t\"} 1\n", id, s.Site, s.Rack, kinds[ft.Kind].Alert, s.Rented)
		}
	}
	b.WriteString("# HELP fleet_error_budget_used_ratio Share of the 30 day error budget spent.\n# TYPE fleet_error_budget_used_ratio gauge\n")
	for _, x := range f.Budgets() {
		fmt.Fprintf(&b, "fleet_error_budget_used_ratio{site=%q} %.4f\n", x.Code, x.UsedPct/100)
	}
	b.WriteString("# HELP fleet_repairs_total Automated repairs by outcome.\n# TYPE fleet_repairs_total counter\n")
	fmt.Fprintf(&b, "fleet_repairs_total{outcome=\"fixed\"} %d\nfleet_repairs_total{outcome=\"escalated\"} %d\n", f.runs["fixed"], f.runs["escalated"])
	return b.String()
}
