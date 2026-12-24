package place

import (
	"fmt"
	"sort"
)

var Policies = []string{"first-fit", "pack", "spread", "balance"}

type Candidate struct {
	Host     string  `json:"host"`
	Rejected string  `json:"rejected,omitempty"`
	Score    float64 `json:"score"`
	CPUAfter float64 `json:"cpu_after"` // share of the overcommitted vCPU limit
	MemAfter float64 `json:"mem_after"`
}

type Decision struct {
	Host       string      `json:"host"`
	Candidates []Candidate `json:"candidates"`
}

func (f Fleet) reject(h Host, v VM, u Usage) string {
	switch {
	case h.Name == v.Host:
		return "source host"
	case h.State != "active":
		return "host is in " + h.State
	case h.CPULevel < v.CPULevel:
		return fmt.Sprintf("CPU level v%d, VM needs v%d", h.CPULevel, v.CPULevel)
	case u.VCPU+v.VCPU > h.Cores*CPUOvercommit:
		return fmt.Sprintf("vCPU: %d free, needs %d", h.Cores*CPUOvercommit-u.VCPU, v.VCPU)
	case u.MemGB+v.MemGB > h.MemGB-ReservedMemGB:
		return fmt.Sprintf("memory: %d GB free, needs %d", h.MemGB-ReservedMemGB-u.MemGB, v.MemGB)
	}
	if v.Group != "" {
		for _, o := range f.VMs {
			if o.Host == h.Name && o.Group == v.Group && o.Name != v.Name {
				return "anti-affinity: " + o.Name + " of " + v.Group + " is here"
			}
		}
	}
	return ""
}

// Place never changes the fleet. Higher score wins; ties go to the first host.
func (f Fleet) Place(v VM, policy string) (Decision, error) {
	known := false
	for _, p := range Policies {
		known = known || p == policy
	}
	if !known {
		return Decision{}, fmt.Errorf("unknown policy %q", policy)
	}
	if v.VCPU < 1 || v.MemGB < 1 {
		return Decision{}, fmt.Errorf("a VM needs at least 1 vCPU and 1 GB")
	}
	d := Decision{}
	usage := f.Usage()
	best := -1.0
	for i, h := range f.Hosts {
		u := usage[h.Name]
		c := Candidate{Host: h.Name, Rejected: f.reject(h, v, u)}
		if c.Rejected == "" {
			c.CPUAfter = float64(u.VCPU+v.VCPU) / float64(h.Cores*CPUOvercommit)
			c.MemAfter = float64(u.MemGB+v.MemGB) / float64(h.MemGB-ReservedMemGB)
			gap := c.CPUAfter - c.MemAfter
			if gap < 0 {
				gap = -gap
			}
			full := (c.CPUAfter + c.MemAfter) / 2
			switch policy {
			case "first-fit":
				c.Score = 1 - float64(i)/float64(len(f.Hosts))
			case "pack":
				c.Score = full
			case "spread":
				c.Score = 1 - full
			case "balance":
				// Fill hosts, but keep CPU and memory in step so neither is left stranded.
				c.Score = 0.4*full + 0.6*(1-gap)
			}
			if c.Score > best {
				best, d.Host = c.Score, h.Name
			}
		}
		d.Candidates = append(d.Candidates, c)
	}
	return d, nil
}

type Move struct {
	VM    string `json:"vm"`
	VCPU  int    `json:"vcpu"`
	MemGB int    `json:"mem_gb"`
	To    string `json:"to,omitempty"`
	Wave  int    `json:"wave,omitempty"`
	Why   string `json:"why,omitempty"`
}

type Drain struct {
	Host    string `json:"host"`
	Moves   []Move `json:"moves"`
	Stuck   []Move `json:"stuck"`
	Waves   int    `json:"waves"`
	Seconds int    `json:"seconds"` // one full memory copy per VM at the link rate
}

// PlanDrain moves the largest VMs first and counts each one against its destination
// before placing the next.
func (f Fleet) PlanDrain(host, policy string, parallel, linkGbit int) (Drain, error) {
	work := f.Clone()
	found := false
	for i := range work.Hosts {
		if work.Hosts[i].Name == host {
			work.Hosts[i].State, found = "draining", true
		}
	}
	if !found {
		return Drain{}, fmt.Errorf("unknown host %q", host)
	}
	if parallel < 1 || linkGbit < 1 {
		return Drain{}, fmt.Errorf("parallel and link_gbit must be at least 1")
	}
	var idx []int
	for i, v := range work.VMs {
		if v.Host == host {
			idx = append(idx, i)
		}
	}
	sort.SliceStable(idx, func(a, b int) bool { return work.VMs[idx[a]].MemGB > work.VMs[idx[b]].MemGB })
	out := Drain{Host: host, Moves: []Move{}, Stuck: []Move{}}
	longest := 0
	for _, i := range idx {
		v := work.VMs[i]
		d, err := work.Place(v, policy)
		if err != nil {
			return Drain{}, err
		}
		m := Move{VM: v.Name, VCPU: v.VCPU, MemGB: v.MemGB, To: d.Host}
		if d.Host == "" {
			m.Why = "no host passes every filter"
			out.Stuck = append(out.Stuck, m)
			continue
		}
		work.VMs[i].Host = d.Host
		m.Wave = len(out.Moves)/parallel + 1
		secs := v.MemGB * 8 * parallel / linkGbit
		if len(out.Moves)%parallel == 0 {
			out.Seconds += longest
			longest = 0
		}
		if secs > longest {
			longest = secs
		}
		out.Waves = m.Wave
		out.Moves = append(out.Moves, m)
	}
	out.Seconds += longest
	return out, nil
}

type Fill struct {
	Policy     string `json:"policy"`
	Placed     int    `json:"placed"`
	Refused    int    `json:"refused"`
	LargeSlots int    `json:"large_slots"` // 8 vCPU / 64 GB VMs that still fit afterwards
	EmptyHosts int    `json:"empty_hosts"`
}

// Compare feeds the same arrival stream to every policy.
func (f Fleet) Compare(arrivals int) []Fill {
	var out []Fill
	for _, p := range Policies {
		work := f.Clone()
		r := Fill{Policy: p}
		seed := uint32(41)
		for n := 0; n < arrivals; n++ {
			seed = seed*1103515245 + 12345
			v := shapes[int(seed>>16)%len(shapes)]
			v.Name, v.CPULevel = fmt.Sprintf("new-%d", n), 2
			d, err := work.Place(v, p)
			if err != nil || d.Host == "" {
				r.Refused++
				continue
			}
			v.Host = d.Host
			work.VMs = append(work.VMs, v)
			r.Placed++
		}
		usage := work.Usage()
		for _, h := range work.Hosts {
			if h.State != "active" {
				continue
			}
			u := usage[h.Name]
			if u.MemGB == 0 {
				r.EmptyHosts++
			}
			r.LargeSlots += min((h.Cores*CPUOvercommit-u.VCPU)/8, (h.MemGB-ReservedMemGB-u.MemGB)/64)
		}
		out = append(out, r)
	}
	return out
}
