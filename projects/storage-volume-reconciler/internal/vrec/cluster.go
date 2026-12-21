package vrec

import (
	"fmt"
	"sort"
	"sync"
)

type Class struct {
	Name    string `json:"name"`
	Backend string `json:"backend"`
}

type Claim struct {
	Name     string   `json:"name"`
	Class    string   `json:"class"`
	SizeGiB  int      `json:"sizeGiB"`
	Access   string   `json:"access"`
	QoSMBps  int      `json:"qosMBps,omitempty"`
	Clients  []string `json:"clients"`
	Workload string   `json:"workload"`
}

type Desired struct {
	Classes []Class `json:"classes"`
	Claims  []Claim `json:"claims"`
}

type Action struct {
	Op      string `json:"op"`
	Claim   string `json:"claim"`
	Backend string `json:"backend"`
	Detail  string `json:"detail"`
}

type Plan struct {
	Actions []Action `json:"actions"`
	Errors  []string `json:"errors"`
}

type Result struct {
	Action Action `json:"action"`
	Status string `json:"status"`
	Error  string `json:"error,omitempty"`
}

type Cluster struct {
	mu      sync.Mutex
	desired Desired
	drivers map[string]Driver
	sims    map[string]*Sim
	order   []string
}

func SeedDesired() Desired {
	return Desired{
		Classes: []Class{{"scaleout-nas", "nas-1"}, {"flash", "flash-1"}},
		Claims: []Claim{
			{Name: "ckpt-train-a", Class: "flash", SizeGiB: 512, Access: "RWX", Clients: []string{"gpu-pool-a"}, Workload: "checkpoint"},
			{Name: "ckpt-train-b", Class: "flash", SizeGiB: 512, Access: "RWX", Clients: []string{"gpu-pool-b"}, Workload: "checkpoint"},
			{Name: "dataset-images", Class: "scaleout-nas", SizeGiB: 1500, Access: "RWX", Clients: []string{"gpu-pool-a", "gpu-pool-b"}, Workload: "dataset"},
			{Name: "dataset-text", Class: "scaleout-nas", SizeGiB: 1000, Access: "RWX", Clients: []string{"gpu-pool-a", "gpu-pool-b"}, Workload: "dataset"},
			{Name: "scratch-eval", Class: "flash", SizeGiB: 256, Access: "RWO", Clients: []string{"gpu-pool-a"}, Workload: "scratch"},
		},
	}
}

func NewCluster() *Cluster {
	c := &Cluster{}
	c.Reset()
	return c
}

func (c *Cluster) Reset() {
	c.mu.Lock()
	defer c.mu.Unlock()
	nas := NewSim("nas-1", ScaleOutNAS, 4096, 1200)
	flash := NewSim("flash-1", FlashNFS, 2048, 3000)
	c.sims = map[string]*Sim{"nas-1": nas, "flash-1": flash}
	c.drivers = map[string]Driver{"nas-1": nas, "flash-1": flash}
	c.order = []string{"nas-1", "flash-1"}
	c.desired = SeedDesired()
}

func (c *Cluster) Desired() Desired {
	c.mu.Lock()
	defer c.mu.Unlock()
	return copyDesired(c.desired)
}

func copyDesired(d Desired) Desired {
	out := Desired{Classes: append([]Class(nil), d.Classes...)}
	for _, cl := range d.Claims {
		cl.Clients = append([]string(nil), cl.Clients...)
		out.Claims = append(out.Claims, cl)
	}
	return out
}

func (c *Cluster) SetDesired(d Desired) {
	c.mu.Lock()
	defer c.mu.Unlock()
	c.desired = copyDesired(d)
}

func (c *Cluster) backendFor(class string) (Driver, bool) {
	for _, cl := range c.desired.Classes {
		if cl.Name == class {
			d, ok := c.drivers[cl.Backend]
			return d, ok
		}
	}
	return nil, false
}

func validate(c *Cluster, cl Claim, seen map[string]bool) []string {
	var errs []string
	add := func(f string, a ...any) { errs = append(errs, cl.Name+": "+fmt.Sprintf(f, a...)) }
	if cl.Name == "" {
		errs = append(errs, "a claim has no name")
		return errs
	}
	if seen[cl.Name] {
		add("duplicate claim name")
	}
	seen[cl.Name] = true
	d, ok := c.backendFor(cl.Class)
	if !ok {
		add("class %q does not map to a backend", cl.Class)
	}
	if cl.SizeGiB <= 0 {
		add("sizeGiB must be positive")
	}
	switch cl.Access {
	case "RWX":
		if len(cl.Clients) == 0 {
			add("RWX needs at least one client")
		}
	case "RWO":
		if len(cl.Clients) != 1 {
			add("RWO needs exactly one client, has %d", len(cl.Clients))
		}
	default:
		add("access must be RWX or RWO, got %q", cl.Access)
	}
	if ok && cl.QoSMBps > 0 && !d.Profile().QoS {
		add("qosMBps set but %s has no QoS: pick a class on a backend that does", d.Name())
	}
	return errs
}

func sameSet(a, b []string) bool {
	x := append([]string(nil), a...)
	y := append([]string(nil), b...)
	sort.Strings(x)
	sort.Strings(y)
	if len(x) != len(y) {
		return false
	}
	for i := range x {
		if x[i] != y[i] {
			return false
		}
	}
	return true
}

// Plan is a pure diff of desired against what the backends report.
func (c *Cluster) Plan() Plan {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.planLocked()
}

func (c *Cluster) planLocked() Plan {
	p := Plan{Actions: []Action{}, Errors: []string{}}
	seen := map[string]bool{}
	wanted := map[string]bool{}
	for _, cl := range c.desired.Claims {
		if errs := validate(c, cl, seen); len(errs) > 0 {
			p.Errors = append(p.Errors, errs...)
			wanted[cl.Name] = true
			continue
		}
		wanted[cl.Name] = true
		d, _ := c.backendFor(cl.Class)
		a := func(op, f string, args ...any) {
			p.Actions = append(p.Actions, Action{Op: op, Claim: cl.Name, Backend: d.Name(), Detail: fmt.Sprintf(f, args...)})
		}
		v, ok := d.Get(cl.Name)
		if !ok {
			a("create", "%d GiB, export to %v, qos %d MB/s", cl.SizeGiB, cl.Clients, cl.QoSMBps)
			continue
		}
		switch {
		case v.SizeGiB < cl.SizeGiB:
			a("expand", "%d to %d GiB", v.SizeGiB, cl.SizeGiB)
		case v.SizeGiB > cl.SizeGiB:
			a("refuse-shrink", "backend has %d GiB, manifest asks %d: quotas only grow", v.SizeGiB, cl.SizeGiB)
		}
		if !v.ExportActive || !sameSet(v.ExportClients, cl.Clients) {
			a("repair-export", "export active=%v clients=%v, want %v", v.ExportActive, v.ExportClients, cl.Clients)
		}
		if d.Profile().QoS && v.QoSMBps != cl.QoSMBps {
			a("set-qos", "%d to %d MB/s", v.QoSMBps, cl.QoSMBps)
		}
	}
	for _, name := range c.order {
		for _, v := range c.drivers[name].List() {
			if !wanted[v.Name] {
				p.Actions = append(p.Actions, Action{Op: "orphan", Claim: v.Name, Backend: name, Detail: fmt.Sprintf("%d GiB on the backend, in no claim: removed only with prune", v.SizeGiB)})
			}
		}
	}
	return p
}

func (c *Cluster) Apply(prune bool) ([]Result, Plan) {
	c.mu.Lock()
	defer c.mu.Unlock()
	plan := c.planLocked()
	results := []Result{}
	claims := map[string]Claim{}
	for _, cl := range c.desired.Claims {
		claims[cl.Name] = cl
	}
	for _, a := range plan.Actions {
		r := Result{Action: a, Status: "applied"}
		d := c.drivers[a.Backend]
		cl := claims[a.Claim]
		var err error
		switch a.Op {
		case "create":
			err = d.Create(Volume{Name: cl.Name, SizeGiB: cl.SizeGiB, ExportClients: cl.Clients, QoSMBps: cl.QoSMBps})
		case "expand":
			err = d.Expand(cl.Name, cl.SizeGiB)
		case "repair-export":
			err = d.SetExport(cl.Name, cl.Clients)
		case "set-qos":
			err = d.SetQoS(cl.Name, cl.QoSMBps)
		case "orphan":
			if prune {
				err = d.Delete(a.Claim)
				r.Status = "pruned"
			} else {
				r.Status = "skipped"
			}
		case "refuse-shrink":
			r.Status = "refused"
		}
		if err != nil {
			r.Status = "failed"
			r.Error = err.Error()
		}
		results = append(results, r)
	}
	return results, c.planLocked()
}

func (c *Cluster) Drift(kind, volume string) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	find := func() (*Sim, Volume, bool) {
		for _, n := range c.order {
			if v, ok := c.sims[n].Get(volume); ok {
				return c.sims[n], v, true
			}
		}
		return nil, Volume{}, false
	}
	switch kind {
	case "drop-export":
		if s, _, ok := find(); ok {
			s.DropExport(volume)
			return nil
		}
	case "shrink-quota":
		if s, v, ok := find(); ok {
			s.ForceSize(volume, v.SizeGiB/2)
			return nil
		}
	case "fill":
		if s, v, ok := find(); ok {
			s.SetUsed(volume, float64(v.SizeGiB)*0.95)
			return nil
		}
	case "orphan":
		c.sims["nas-1"].AddOrphan("old-experiment-"+fmt.Sprint(len(c.sims["nas-1"].List())), 200)
		return nil
	default:
		return fmt.Errorf("unknown drift %q", kind)
	}
	return fmt.Errorf("volume %q is not on any backend yet: reconcile first", volume)
}

type Patch struct {
	Claim   string `json:"claim"`
	QoSMBps *int   `json:"qosMBps,omitempty"`
	SizeGiB *int   `json:"sizeGiB,omitempty"`
}

func (c *Cluster) Patch(p Patch) error {
	c.mu.Lock()
	defer c.mu.Unlock()
	for i := range c.desired.Claims {
		if c.desired.Claims[i].Name == p.Claim {
			if p.QoSMBps != nil {
				c.desired.Claims[i].QoSMBps = *p.QoSMBps
			}
			if p.SizeGiB != nil {
				c.desired.Claims[i].SizeGiB = *p.SizeGiB
			}
			return nil
		}
	}
	return fmt.Errorf("no claim %q in the manifest", p.Claim)
}

type BackendState struct {
	Name        string   `json:"name"`
	Profile     Profile  `json:"profile"`
	CapacityGiB int      `json:"capacityGiB"`
	ReservedGiB int      `json:"reservedGiB"`
	BandwidthMB int      `json:"bandwidthMBps"`
	Volumes     []Volume `json:"volumes"`
}

func (c *Cluster) Backends() []BackendState {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.backendsLocked()
}

func (c *Cluster) backendsLocked() []BackendState {
	out := []BackendState{}
	for _, n := range c.order {
		s := c.sims[n]
		out = append(out, BackendState{Name: n, Profile: s.Profile(), CapacityGiB: s.CapacityGiB(), ReservedGiB: s.ReservedGiB(), BandwidthMB: s.BandwidthMBps(), Volumes: s.List()})
	}
	return out
}
