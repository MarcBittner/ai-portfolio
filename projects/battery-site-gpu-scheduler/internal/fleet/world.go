package fleet

import (
	"errors"
	"fmt"
	"math"
	"slices"
	"sort"
)

var (
	ErrInvalid  = errors.New("invalid request")
	ErrNotFound = errors.New("not found")
)

type Node struct {
	ID    string `json:"id"`
	Site  string `json:"site"`
	Stage int    `json:"stage"`
	// Fault blocks the next gate until a technician clears it.
	Fault       string `json:"fault,omitempty"`
	Quarantined bool   `json:"quarantined"`
	Job         string `json:"job,omitempty"`
}

type Site struct {
	ID          string      `json:"id"`
	Name        string      `json:"name"`
	ServiceKW   float64     `json:"serviceKW"`
	BatteryKWh  float64     `json:"batteryKWh"`
	BatteryKW   float64     `json:"batteryKW"`
	SoCKWh      float64     `json:"socKWh"`
	Building    [24]float64 `json:"-"`
	HeatWave    bool        `json:"heatWave"`
	PumpFault   bool        `json:"pumpFault"`
	Surge       bool        `json:"surge"`
	Unreachable bool        `json:"unreachable"`
	Last        Hour        `json:"last"`
}

type Job struct {
	ID       string `json:"id"`
	Tenant   string `json:"tenant"`
	Priority string `json:"priority"`
	GPUs     int    `json:"gpus"`
	Hours    int    `json:"hours"`
	Left     int    `json:"left"`
	State    string `json:"state"`
	Site     string `json:"site,omitempty"`
	Note     string `json:"note"`
}

type World struct {
	Hour  int     `json:"hour"`
	Sites []*Site `json:"sites"`
	Nodes []*Node `json:"nodes"`
	Jobs  []*Job  `json:"jobs"`
	Audit []Entry `json:"audit"`
	seq   int
}

func profile(peak float64, open, close int) (p [24]float64) {
	for h := range p {
		switch {
		case h >= open && h < close:
			p[h] = peak
			if h == open || h == close-1 {
				p[h] = peak * 0.75
			}
		default:
			p[h] = peak * 0.3
		}
	}
	return
}

// New returns the starting fleet: invented sites, one of them with nodes still to be brought up.
func New() *World {
	w := &World{Hour: 14}
	add := func(id, name string, svc, kwh, kw float64, b [24]float64, nodes, serving int) {
		w.Sites = append(w.Sites, &Site{ID: id, Name: name, ServiceKW: svc, BatteryKWh: kwh, BatteryKW: kw, SoCKWh: kwh * 0.7, Building: b})
		for i := 1; i <= nodes; i++ {
			n := &Node{ID: fmt.Sprintf("%s-n%02d", id, i), Site: id}
			if i <= serving {
				n.Stage = len(Gates)
			}
			w.Nodes = append(w.Nodes, n)
		}
	}
	add("cold", "Cold storage warehouse", 200, 160, 60, profile(105, 6, 20), 8, 8)
	add("grocer", "Neighbourhood grocery", 120, 40, 20, profile(89, 7, 22), 10, 10)
	add("shop", "Machine shop", 150, 60, 30, profile(96, 7, 17), 6, 6)
	add("storage", "Self-storage lot", 100, 120, 40, profile(22, 8, 19), 6, 2)
	w.node("storage-n04").Fault = "secure boot: firmware measurement does not match the approved image"
	w.node("storage-n05").Fault = "burn-in: uncorrectable GPU memory errors on GPU 2"
	for _, s := range w.Sites {
		s.Last = s.step(w.Hour, s.SoCKWh, 0, w.serving(s.ID))
	}
	w.log("system", "fleet loaded", "4 sites")
	for _, j := range []struct {
		tenant, pri string
		gpus, hours int
	}{{"northwind", "serving", 8, 12}, {"lumen", "batch", 12, 6}} {
		w.Submit(j.tenant, j.pri, j.gpus, j.hours)
	}
	return w
}

func (w *World) site(id string) *Site {
	for _, s := range w.Sites {
		if s.ID == id {
			return s
		}
	}
	return nil
}

func (w *World) node(id string) *Node {
	for _, n := range w.Nodes {
		if n.ID == id {
			return n
		}
	}
	return nil
}

func (w *World) serving(site string) (c int) {
	for _, n := range w.Nodes {
		if n.Site == site && n.Stage == len(Gates) && !n.Quarantined {
			c++
		}
	}
	return
}

func (w *World) free(site string) (out []*Node) {
	for _, n := range w.Nodes {
		if n.Site == site && n.Stage == len(Gates) && !n.Quarantined && n.Job == "" {
			out = append(out, n)
		}
	}
	return
}

// load counts busy and idle nodes at a site, h hours from now, assuming running jobs finish on time.
func (w *World) load(site string, h int) (busy, idle int) {
	for _, n := range w.Nodes {
		if n.Site != site || n.Stage != len(Gates) || n.Quarantined {
			continue
		}
		if j := w.job(n.Job); j != nil && j.Left > h {
			busy++
		} else {
			idle++
		}
	}
	return
}

func (w *World) job(id string) *Job {
	for _, j := range w.Jobs {
		if j.ID == id {
			return j
		}
	}
	return nil
}

// Forecast runs a site forward with an extra job of addNodes nodes for addHours hours.
func (w *World) Forecast(s *Site, addNodes, addHours, horizon int) []Hour {
	soc := s.SoCKWh
	out := make([]Hour, 0, horizon)
	for h := 0; h < horizon; h++ {
		busy, idle := w.load(s.ID, h)
		if h < addHours {
			busy, idle = busy+addNodes, max(0, idle-addNodes)
		}
		r := s.step(w.Hour+h, soc, busy, idle)
		soc = r.SoCKWh
		out = append(out, r)
	}
	return out
}

type Verdict struct {
	Site    string  `json:"site"`
	Name    string  `json:"name"`
	Free    int     `json:"freeGPUs"`
	Fits    bool    `json:"fits"`
	Reason  string  `json:"reason"`
	MinSoC  float64 `json:"minSoCKWh"`
	PeakKW  float64 `json:"peakKW"`
	LimitKW float64 `json:"limitKW"`
}

type Plan struct {
	Verdicts []Verdict `json:"verdicts"`
	Chosen   string    `json:"chosen"`
	// CountOnly is where a scheduler that looks only at free GPUs would have put the job.
	CountOnly      string `json:"countOnly"`
	CountOnlyShort string `json:"countOnlyShort"`
}

// Plan judges every site on free GPUs and on the power forecast for the job's whole run.
func (w *World) Plan(gpus, hours int) Plan {
	need := (gpus + nodeGPUs - 1) / nodeGPUs
	var p Plan
	best, mostFree := math.Inf(-1), 0
	for _, s := range w.Sites {
		free := len(w.free(s.ID))
		v := Verdict{Site: s.ID, Name: s.Name, Free: free * nodeGPUs, LimitKW: s.LimitKW(), MinSoC: s.SoCKWh}
		short, from, worst := "", -1, 0.0
		for _, r := range w.Forecast(s, need, hours, hours) {
			total := r.BuildingKW + r.ComputeKW + r.CoolingKW
			v.PeakKW, v.MinSoC = math.Max(v.PeakKW, total), math.Min(v.MinSoC, r.SoCKWh)
			if r.ShortfallKW > 0.05 {
				if from < 0 {
					from = r.Hour
				}
				worst = math.Max(worst, r.ShortfallKW)
			}
		}
		if from >= 0 {
			short = fmt.Sprintf("from %02d:00 the battery is at its reserve and the site would be up to %.1f kW over its %.0f kW limit", from, worst, s.LimitKW())
		}
		switch {
		case s.Unreachable:
			v.Reason = "site link is down"
		case free < need:
			v.Reason = fmt.Sprintf("needs %d free GPUs, has %d", need*nodeGPUs, free*nodeGPUs)
		case short != "":
			v.Reason = short
		default:
			v.Fits = true
			v.Reason = fmt.Sprintf("peak %.0f of %.0f kW, battery stays at or above %.0f kWh", v.PeakKW, v.LimitKW, v.MinSoC)
			if score := (v.MinSoC-s.ReserveKWh())/2 + (v.LimitKW - v.PeakKW); score > best {
				best, p.Chosen = score, s.ID
			}
		}
		if !s.Unreachable && free >= need && free > mostFree {
			mostFree, p.CountOnly, p.CountOnlyShort = free, s.ID, short
		}
		p.Verdicts = append(p.Verdicts, v)
	}
	return p
}

func (w *World) place(j *Job) Plan {
	p := w.Plan(j.GPUs, j.Left)
	if p.Chosen == "" {
		j.State, j.Site, j.Note = "queued", "", "no site has both the GPUs and the power for the whole run"
		return p
	}
	for _, n := range w.free(p.Chosen)[:(j.GPUs+nodeGPUs-1)/nodeGPUs] {
		n.Job = j.ID
	}
	j.State, j.Site, j.Note = "running", p.Chosen, "placed on whole nodes; no node is shared between tenants"
	w.log("scheduler", "placed "+j.ID, fmt.Sprintf("%s, %d GPUs for %s", p.Chosen, j.GPUs, j.Tenant))
	return p
}

var Tenants = []string{"northwind", "lumen", "acre"}

func (w *World) Submit(tenant, priority string, gpus, hours int) (*Job, Plan, error) {
	if !slices.Contains(Tenants, tenant) || (priority != "serving" && priority != "batch") || gpus < 1 || gpus > 64 || hours < 1 || hours > 24 {
		return nil, Plan{}, fmt.Errorf("%w: pick a tenant and a priority, 1 to 64 GPUs, 1 to 24 hours", ErrInvalid)
	}
	if len(w.Jobs) >= 40 {
		return nil, Plan{}, fmt.Errorf("%w: job limit reached, press Reset", ErrInvalid)
	}
	w.seq++
	j := &Job{ID: fmt.Sprintf("job-%03d", w.seq), Tenant: tenant, Priority: priority, GPUs: gpus, Hours: hours, Left: hours}
	p := w.place(j)
	w.Jobs = append(w.Jobs, j)
	return j, p, nil
}

func (w *World) release(j *Job) {
	for _, n := range w.Nodes {
		if n.Job == j.ID {
			n.Job = ""
		}
	}
}

func (w *World) evict(j *Job, why string) {
	w.release(j)
	w.log("scheduler", "moved off "+j.ID, j.Site+": "+why)
	w.place(j)
	if j.State == "running" {
		j.Note = "moved here: " + why
	} else {
		j.Note = "waiting: " + why
	}
}

func (w *World) running(site string) (out []*Job) {
	for _, j := range w.Jobs {
		if j.State == "running" && j.Site == site {
			out = append(out, j)
		}
	}
	// batch first, newest first: the order jobs are shed in
	sort.SliceStable(out, func(a, b int) bool {
		if out[a].Priority != out[b].Priority {
			return out[a].Priority == "batch"
		}
		return out[a].ID > out[b].ID
	})
	return
}

// shed moves jobs off a site until this hour's power balance holds.
func (w *World) shed(s *Site) {
	for {
		busy, idle := w.load(s.ID, 0)
		r := s.step(w.Hour, s.SoCKWh, busy, idle)
		jobs := w.running(s.ID)
		if r.ShortfallKW <= 0.05 || len(jobs) == 0 {
			return
		}
		w.evict(jobs[0], fmt.Sprintf("%s was %.0f kW over its power limit", s.ID, r.ShortfallKW))
	}
}

// Advance moves the clock one hour.
func (w *World) Advance() {
	for _, s := range w.Sites {
		w.shed(s)
	}
	for _, s := range w.Sites {
		busy, idle := w.load(s.ID, 0)
		s.Last = s.step(w.Hour, s.SoCKWh, busy, idle)
		s.SoCKWh = s.Last.SoCKWh
	}
	w.Hour = (w.Hour + 1) % 24
	for _, j := range w.Jobs {
		if j.State == "running" {
			if j.Left--; j.Left == 0 {
				w.release(j)
				j.State, j.Note = "done", "finished"
			}
		}
	}
	for _, j := range w.Jobs {
		if j.State == "queued" {
			w.place(j)
		}
	}
}

// Inject toggles a fault on a site and lets the scheduler react at once.
func (w *World) Inject(site, kind string) error {
	s := w.site(site)
	if s == nil {
		return ErrNotFound
	}
	switch kind {
	case "heat":
		s.HeatWave = !s.HeatWave
	case "pump":
		s.PumpFault = !s.PumpFault
	case "surge":
		s.Surge = !s.Surge
	case "link":
		s.Unreachable = !s.Unreachable
	default:
		return fmt.Errorf("%w: unknown fault", ErrInvalid)
	}
	w.log("operator", "toggled "+kind, site)
	if s.Unreachable {
		for _, j := range w.running(s.ID) {
			w.evict(j, s.ID+" stopped answering")
		}
	}
	w.shed(s)
	busy, idle := w.load(s.ID, 0)
	s.Last = s.step(w.Hour, s.SoCKWh, busy, idle)
	return nil
}
