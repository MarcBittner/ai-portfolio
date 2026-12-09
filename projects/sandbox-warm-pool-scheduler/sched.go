package main

import (
	"fmt"
	"sort"
	"strings"
	"sync"
)

type Profile struct {
	Name       string `json:"name"`
	Label      string `json:"label"`
	CPU        int    `json:"cpu"`
	ImageMB    int    `json:"image_mb"`
	BootMs     int    `json:"boot_ms"`
	WarmTarget int    `json:"warm_target"`
}

var profiles = []Profile{
	{"linux-dev", "Linux dev sandbox", 2, 900, 1800, 3},
	{"browser", "Headless browser", 2, 1400, 2600, 2},
	{"build-runner", "Build runner", 4, 2200, 3400, 2},
}

const (
	pullMBps    = 250
	claimMs     = 30
	netAttachMs = 40
	maxPerTen   = 6
	hostCPU     = 16
)

func profileByName(n string) *Profile {
	for i := range profiles {
		if profiles[i].Name == n {
			return &profiles[i]
		}
	}
	return nil
}

func pullMs(p *Profile) int { return p.ImageMB * 1000 / pullMBps }

type Host struct {
	ID      string          `json:"id"`
	Zone    string          `json:"zone"`
	CPU     int             `json:"cpu"`
	Used    int             `json:"used"`
	Healthy bool            `json:"healthy"`
	Cached  map[string]bool `json:"cached"`
}

type Sandbox struct {
	ID      string   `json:"id"`
	Tenant  string   `json:"tenant"`
	Profile string   `json:"profile"`
	Host    string   `json:"host"`
	State   string   `json:"state"`
	From    string   `json:"from"`
	StartMs int      `json:"start_ms"`
	ReadyAt int      `json:"ready_at"`
	IP      string   `json:"ip"`
	Egress  []string `json:"egress"`
}

type Tenant struct {
	Name   string   `json:"name"`
	Subnet string   `json:"subnet"`
	Egress []string `json:"egress"`
	next   int
}

type Part struct {
	Name string `json:"name"`
	Ms   int    `json:"ms"`
}

type Result struct {
	OK      bool     `json:"ok"`
	Error   string   `json:"error,omitempty"`
	Sandbox *Sandbox `json:"sandbox,omitempty"`
	Source  string   `json:"source,omitempty"`
	StartMs int      `json:"start_ms"`
	Parts   []Part   `json:"parts,omitempty"`
	Trace   []string `json:"trace"`
}

type Cluster struct {
	mu          sync.Mutex
	Now         int
	hosts       []*Host
	sandboxes   []*Sandbox
	tenants     map[string]*Tenant
	seq         int
	isolationOn bool
}

func NewCluster() *Cluster {
	c := &Cluster{tenants: map[string]*Tenant{}, isolationOn: true}
	all := map[string]bool{"linux-dev": true, "browser": true, "build-runner": true}
	c.hosts = []*Host{
		{ID: "h1", Zone: "zone-a", CPU: hostCPU, Healthy: true, Cached: all},
		{ID: "h2", Zone: "zone-a", CPU: hostCPU, Healthy: true, Cached: map[string]bool{"linux-dev": true, "browser": true}},
		{ID: "h3", Zone: "zone-b", CPU: hostCPU, Healthy: true, Cached: map[string]bool{"linux-dev": true}},
		{ID: "h4", Zone: "zone-b", CPU: hostCPU, Healthy: true, Cached: map[string]bool{}},
	}
	c.reconcilePools(nil)
	for _, s := range c.sandboxes {
		s.ReadyAt = 0
	}
	return c
}

func (c *Cluster) placeHost(p *Profile) *Host {
	var cand []*Host
	for _, h := range c.hosts {
		if h.Healthy && h.CPU-h.Used >= p.CPU {
			cand = append(cand, h)
		}
	}
	sort.SliceStable(cand, func(i, j int) bool {
		a, b := cand[i], cand[j]
		if a.Cached[p.Name] != b.Cached[p.Name] {
			return a.Cached[p.Name]
		}
		if a.CPU-a.Used != b.CPU-b.Used {
			return a.CPU-a.Used > b.CPU-b.Used
		}
		return a.ID < b.ID
	})
	if len(cand) == 0 {
		return nil
	}
	return cand[0]
}

func (c *Cluster) nextID(prefix string) string {
	c.seq++
	return fmt.Sprintf("%s-%03d", prefix, c.seq)
}

func (c *Cluster) host(id string) *Host {
	for _, h := range c.hosts {
		if h.ID == id {
			return h
		}
	}
	return nil
}

func (c *Cluster) warmCount(profile string) (ready, filling int) {
	for _, s := range c.sandboxes {
		if s.State == "warm" && s.Profile == profile {
			if s.ReadyAt <= c.Now {
				ready++
			} else {
				filling++
			}
		}
	}
	return
}

// reconcilePools is the desired-versus-actual loop: every profile is topped up to its warm target.
func (c *Cluster) reconcilePools(trace *[]string) {
	for i := range profiles {
		p := &profiles[i]
		r, f := c.warmCount(p.Name)
		for n := r + f; n < p.WarmTarget; n++ {
			h := c.placeHost(p)
			if h == nil {
				if trace != nil {
					*trace = append(*trace, "pool "+p.Name+": below target and no host has room")
				}
				break
			}
			wait := p.BootMs
			note := "image cached"
			if !h.Cached[p.Name] {
				wait += pullMs(p)
				note = "image pulled first"
				h.Cached[p.Name] = true
			}
			h.Used += p.CPU
			s := &Sandbox{ID: c.nextID("wp"), Profile: p.Name, Host: h.ID, State: "warm", From: "pool", ReadyAt: c.Now + wait}
			c.sandboxes = append(c.sandboxes, s)
			if trace != nil {
				*trace = append(*trace, fmt.Sprintf("pool %s: refill %s on %s, ready in %d ms (%s)", p.Name, s.ID, h.ID, wait, note))
			}
		}
	}
}

func (c *Cluster) tenantCount(name string) int {
	n := 0
	for _, s := range c.sandboxes {
		if s.State == "running" && s.Tenant == name {
			n++
		}
	}
	return n
}

func (c *Cluster) ensureTenant(name string, allow []string, trace *[]string) *Tenant {
	t, ok := c.tenants[name]
	if !ok {
		t = &Tenant{Name: name, Subnet: fmt.Sprintf("10.%d.0.0/24", 20+len(c.tenants)), next: 2}
		c.tenants[name] = t
		*trace = append(*trace, fmt.Sprintf("tenant %s: new network namespace policy, subnet %s, egress default-deny", name, t.Subnet))
	}
	for _, a := range allow {
		have := false
		for _, e := range t.Egress {
			if e == a {
				have = true
			}
		}
		if !have {
			t.Egress = append(t.Egress, a)
			*trace = append(*trace, "tenant "+name+": egress allowlist gains "+a)
		}
	}
	return t
}

func (c *Cluster) Start(line string) Result {
	c.mu.Lock()
	defer c.mu.Unlock()
	req, err := ParseLine(line)
	if err != nil {
		return Result{Error: err.Error(), Trace: []string{"rejected before scheduling: " + err.Error()}}
	}
	return c.startLocked(req)
}

func (c *Cluster) startLocked(req Req) Result {
	trace := []string{fmt.Sprintf("request: %s for tenant %s", req.Profile, req.Tenant)}
	p := profileByName(req.Profile)
	if c.tenantCount(req.Tenant) >= maxPerTen {
		e := fmt.Sprintf("quota: tenant %s already has %d sandboxes", req.Tenant, maxPerTen)
		return Result{Error: e, Trace: append(trace, e)}
	}
	t := c.ensureTenant(req.Tenant, req.Allow, &trace)
	var sb *Sandbox
	for _, s := range c.sandboxes {
		if s.State == "warm" && s.Profile == p.Name && s.ReadyAt <= c.Now {
			sb = s
			break
		}
	}
	res := Result{Trace: trace}
	if sb != nil {
		sb.State, sb.From = "running", "warm pool"
		res.Parts = []Part{{"claim a warm sandbox", claimMs}, {"attach tenant network namespace", netAttachMs}}
		res.Trace = append(res.Trace, fmt.Sprintf("warm pool hit: %s on %s, no image pull, no boot", sb.ID, sb.Host))
	} else {
		h := c.placeHost(p)
		if h == nil {
			e := "no healthy host has " + fmt.Sprint(p.CPU) + " free CPU"
			res.Error = e
			res.Trace = append(res.Trace, e)
			return res
		}
		if !h.Cached[p.Name] {
			res.Parts = append(res.Parts, Part{"pull image (" + fmt.Sprint(p.ImageMB) + " MB)", pullMs(p)})
			h.Cached[p.Name] = true
			res.Trace = append(res.Trace, "pool empty; cold start on "+h.ID+" which does not have the image")
		} else {
			res.Trace = append(res.Trace, "pool empty; cold start on "+h.ID+" which has the image cached")
		}
		res.Parts = append(res.Parts, Part{"boot microVM", p.BootMs}, Part{"attach tenant network namespace", netAttachMs})
		h.Used += p.CPU
		sb = &Sandbox{ID: c.nextID("sb"), Profile: p.Name, Host: h.ID, State: "running", From: "cold boot"}
		c.sandboxes = append(c.sandboxes, sb)
	}
	total := 0
	for _, pt := range res.Parts {
		total += pt.Ms
	}
	sb.Tenant, sb.StartMs, sb.ReadyAt = req.Tenant, total, c.Now+total
	sb.IP = fmt.Sprintf("%s%d", strings.TrimSuffix(t.Subnet, "0/24"), t.next)
	t.next++
	sb.Egress = append([]string{}, t.Egress...)
	res.OK, res.Sandbox, res.Source, res.StartMs = true, sb, sb.From, total
	res.Trace = append(res.Trace, fmt.Sprintf("%s ready at %s in %d ms", sb.ID, sb.IP, total))
	c.reconcilePools(&res.Trace)
	return res
}

func (c *Cluster) Advance(ms int) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if ms < 0 {
		ms = 0
	}
	if ms > 60000 {
		ms = 60000
	}
	c.Now += ms
	c.reconcilePools(nil)
}

func (c *Cluster) Retire(id string) bool {
	c.mu.Lock()
	defer c.mu.Unlock()
	for i, s := range c.sandboxes {
		if s.ID == id {
			if h := c.host(s.Host); h != nil {
				h.Used -= profileByName(s.Profile).CPU
			}
			c.sandboxes = append(c.sandboxes[:i], c.sandboxes[i+1:]...)
			c.reconcilePools(nil)
			return true
		}
	}
	return false
}

type Burst struct {
	Results []Result `json:"results"`
	Warm    int      `json:"warm_hits"`
	Cold    int      `json:"cold_starts"`
	Failed  int      `json:"failed"`
	P50     int      `json:"p50_ms"`
	P95     int      `json:"p95_ms"`
}

func pct(v []int, q float64) int {
	if len(v) == 0 {
		return 0
	}
	sort.Ints(v)
	i := int(q*float64(len(v))+0.999999) - 1
	if i < 0 {
		i = 0
	}
	if i >= len(v) {
		i = len(v) - 1
	}
	return v[i]
}

func (c *Cluster) Burst(n int, profile string) Burst {
	c.mu.Lock()
	defer c.mu.Unlock()
	if n < 1 {
		n = 1
	}
	if n > 16 {
		n = 16
	}
	var b Burst
	var ms []int
	for i := 0; i < n; i++ {
		r := c.startLocked(Req{Tenant: fmt.Sprintf("burst-%c", 'a'+i%4), Profile: profile})
		r.Trace = nil
		b.Results = append(b.Results, r)
		switch {
		case !r.OK:
			b.Failed++
		case r.Source == "warm pool":
			b.Warm++
			ms = append(ms, r.StartMs)
		default:
			b.Cold++
			ms = append(ms, r.StartMs)
		}
	}
	b.P50, b.P95 = pct(ms, 0.5), pct(ms, 0.95)
	return b
}

type Recovery struct {
	Old     string `json:"old"`
	Tenant  string `json:"tenant"`
	New     string `json:"new"`
	Host    string `json:"host"`
	StartMs int    `json:"start_ms"`
	Source  string `json:"source"`
	Error   string `json:"error,omitempty"`
}

type FailReport struct {
	Host      string     `json:"host"`
	Lost      int        `json:"warm_lost"`
	Recovered []Recovery `json:"recovered"`
	Trace     []string   `json:"trace"`
}

func (c *Cluster) FailHost(id string) (FailReport, bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	h := c.host(id)
	if h == nil || !h.Healthy {
		return FailReport{}, false
	}
	h.Healthy = false
	rep := FailReport{Host: id, Trace: []string{"host " + id + " stopped answering health checks: marked unhealthy, cordoned"}}
	var keep []*Sandbox
	var redo []*Sandbox
	for _, s := range c.sandboxes {
		switch {
		case s.Host != id:
			keep = append(keep, s)
		case s.State == "warm":
			rep.Lost++
		default:
			redo = append(redo, s)
		}
	}
	c.sandboxes = keep
	h.Used = 0
	rep.Trace = append(rep.Trace, fmt.Sprintf("%d warm sandboxes and %d running sandboxes were on it", rep.Lost, len(redo)))
	for _, s := range redo {
		r := c.startLocked(Req{Tenant: s.Tenant, Profile: s.Profile})
		rc := Recovery{Old: s.ID, Tenant: s.Tenant, Error: r.Error}
		if r.OK {
			rc.New, rc.Host, rc.StartMs, rc.Source = r.Sandbox.ID, r.Sandbox.Host, r.StartMs, r.Source
		}
		rep.Recovered = append(rep.Recovered, rc)
	}
	rep.Trace = append(rep.Trace, "reconcile: running sandboxes rescheduled on healthy hosts, pools refilled")
	return rep, true
}

type ProbeResult struct {
	Allowed bool   `json:"allowed"`
	Leak    bool   `json:"leak"`
	Rule    string `json:"rule"`
}

func (c *Cluster) find(id string) *Sandbox {
	for _, s := range c.sandboxes {
		if s.ID == id && s.State == "running" {
			return s
		}
	}
	return nil
}

func (c *Cluster) Probe(from, to string) (ProbeResult, string) {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.probeLocked(from, to)
}

func (c *Cluster) probeLocked(from, to string) (ProbeResult, string) {
	a := c.find(from)
	if a == nil {
		return ProbeResult{}, "unknown or not running sandbox: " + from
	}
	if to == "169.254.169.254" {
		return ProbeResult{Rule: "node metadata address blocked at the host firewall for every tenant"}, ""
	}
	if b := c.find(to); b != nil {
		if a.Tenant == b.Tenant {
			return ProbeResult{Allowed: true, Rule: "same tenant: " + a.Tenant + " subnet"}, ""
		}
		if c.isolationOn {
			return ProbeResult{Rule: "tenant boundary: " + a.Tenant + " to " + b.Tenant + " is default-deny"}, ""
		}
		return ProbeResult{Allowed: true, Leak: true, Rule: "no tenant boundary: " + a.Tenant + " reached " + b.Tenant}, ""
	}
	if !strings.Contains(to, ".") {
		return ProbeResult{}, "target is neither a running sandbox nor a hostname: " + to
	}
	for _, e := range c.tenants[a.Tenant].Egress {
		if e == to {
			return ProbeResult{Allowed: true, Rule: "egress allowlist for " + a.Tenant}, ""
		}
	}
	if c.isolationOn {
		return ProbeResult{Rule: "egress default-deny: " + to + " is not on the allowlist for " + a.Tenant}, ""
	}
	return ProbeResult{Allowed: true, Leak: true, Rule: "no egress control: " + a.Tenant + " reached " + to}, ""
}

type Matrix struct {
	Pairs   int    `json:"cross_tenant_pairs"`
	Denied  int    `json:"denied"`
	Leaks   int    `json:"leaks"`
	Example string `json:"example,omitempty"`
}

func (c *Cluster) CrossTenantMatrix() Matrix {
	c.mu.Lock()
	defer c.mu.Unlock()
	var m Matrix
	for _, a := range c.sandboxes {
		for _, b := range c.sandboxes {
			if a.State != "running" || b.State != "running" || a.Tenant == b.Tenant {
				continue
			}
			m.Pairs++
			r, _ := c.probeLocked(a.ID, b.ID)
			if r.Allowed {
				m.Leaks++
				if m.Example == "" {
					m.Example = a.ID + " to " + b.ID + ": " + r.Rule
				}
			} else {
				m.Denied++
			}
		}
	}
	return m
}

func (c *Cluster) SetIsolation(on bool) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.isolationOn = on
}

type State struct {
	Now       int        `json:"now_ms"`
	Isolation bool       `json:"isolation"`
	Hosts     []Host     `json:"hosts"`
	Pools     []PoolView `json:"pools"`
	Running   []Sandbox  `json:"running"`
	Tenants   []Tenant   `json:"tenants"`
	Profiles  []Profile  `json:"profiles"`
}

type PoolView struct {
	Profile string `json:"profile"`
	Target  int    `json:"target"`
	Ready   int    `json:"ready"`
	Filling int    `json:"filling"`
}

func (c *Cluster) Snapshot() State {
	c.mu.Lock()
	defer c.mu.Unlock()
	st := State{Now: c.Now, Isolation: c.isolationOn, Profiles: profiles, Hosts: []Host{}, Running: []Sandbox{}, Tenants: []Tenant{}, Pools: []PoolView{}}
	for _, h := range c.hosts {
		cp := *h
		cp.Cached = map[string]bool{}
		for k, v := range h.Cached {
			cp.Cached[k] = v
		}
		st.Hosts = append(st.Hosts, cp)
	}
	for _, p := range profiles {
		r, f := c.warmCount(p.Name)
		st.Pools = append(st.Pools, PoolView{p.Name, p.WarmTarget, r, f})
	}
	for _, s := range c.sandboxes {
		if s.State == "running" {
			st.Running = append(st.Running, *s)
		}
	}
	names := make([]string, 0, len(c.tenants))
	for n := range c.tenants {
		names = append(names, n)
	}
	sort.Strings(names)
	for _, n := range names {
		st.Tenants = append(st.Tenants, *c.tenants[n])
	}
	return st
}
