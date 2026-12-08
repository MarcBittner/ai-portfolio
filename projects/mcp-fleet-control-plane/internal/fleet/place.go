package fleet

import (
	"fmt"
	"hash/fnv"
	"sort"
)

type Violation struct {
	Kind    string `json:"kind"`
	Subject string `json:"subject"`
	Detail  string `json:"detail"`
	Tenant  string `json:"tenant,omitempty"`
}

type load struct {
	cpu, mem int
	tenants  map[string]bool
	works    map[string]bool
}

func (c *Cluster) loads() map[string]*load {
	m := map[string]*load{}
	for _, n := range c.Nodes {
		m[n.ID] = &load{tenants: map[string]bool{}, works: map[string]bool{}}
	}
	for k, nid := range c.Assign {
		wid, _ := splitKey(k)
		w, l := c.Workload(wid), m[nid]
		if w == nil || l == nil {
			continue
		}
		l.cpu += w.CPU
		l.mem += w.Mem
		l.tenants[w.Tenant] = true
		l.works[wid] = true
	}
	return m
}

func hash(s string) uint32 {
	h := fnv.New32a()
	h.Write([]byte(s))
	return h.Sum32()
}

// Place keeps every instance that is still on a live node and places the rest. Instances only move
// when their node is gone, so a failure moves the minimum.
func (c *Cluster) Place() {
	want := map[string]bool{}
	for _, in := range c.Instances() {
		want[in.Key] = true
	}
	for k, nid := range c.Assign {
		if n := c.Node(nid); !want[k] || n == nil || !n.Up {
			delete(c.Assign, k)
		}
	}
	for _, in := range c.Instances() {
		if _, ok := c.Assign[in.Key]; ok {
			continue
		}
		if n := c.pick(in); n != "" {
			c.Assign[in.Key] = n
		}
	}
}

func (c *Cluster) pick(in Inst) string {
	loads := c.loads()
	zones := map[string]int{}
	for k, nid := range c.Assign {
		if wid, _ := splitKey(k); wid == in.W.ID() {
			zones[c.Node(nid).Zone]++
		}
	}
	best, bestKey := "", [3]uint32{}
	for _, n := range c.Nodes {
		l := loads[n.ID]
		if !n.Up || n.Cordoned || l.cpu+in.W.CPU > n.CPU || l.mem+in.W.Mem > n.Mem || l.works[in.W.ID()] {
			continue
		}
		rank, ok := uint32(1), true
		if l.tenants[in.W.Tenant] {
			rank = 0
		}
		for t := range l.tenants {
			if t == in.W.Tenant {
				continue
			}
			rank = 2
			if in.W.Dedicated || c.dedicatedTenant(t) {
				ok = false
			}
		}
		if !ok {
			continue
		}
		key := [3]uint32{uint32(zones[n.Zone]), rank, hash(in.Key + "@" + n.ID)}
		if best == "" || less(key, bestKey) {
			best, bestKey = n.ID, key
		}
	}
	return best
}

func less(a, b [3]uint32) bool {
	for i := range a {
		if a[i] != b[i] {
			return a[i] < b[i]
		}
	}
	return false
}

func (c *Cluster) dedicatedTenant(t string) bool {
	for _, w := range c.Workloads {
		if w.Tenant == t && w.Dedicated {
			return true
		}
	}
	return false
}

func (c *Cluster) Check() []Violation {
	out := []Violation{}
	loads := c.loads()
	zonesUp := map[string]bool{}
	for _, n := range c.Nodes {
		if n.Up {
			zonesUp[n.Zone] = true
		}
		l := loads[n.ID]
		if l.cpu > n.CPU || l.mem > n.Mem {
			out = append(out, Violation{"overcommit", n.ID, fmt.Sprintf("%s uses %d/%d mCPU, %d/%d MB", n.ID, l.cpu, n.CPU, l.mem, n.Mem), ""})
		}
		if n.Cordoned && len(nodeInsts(c, n.ID)) > 0 {
			out = append(out, Violation{"on-cordoned-node", n.ID, fmt.Sprintf("%s is cordoned but still runs %d instances", n.ID, len(nodeInsts(c, n.ID))), ""})
		}
		for t := range l.tenants {
			if len(l.tenants) > 1 && c.dedicatedTenant(t) {
				out = append(out, Violation{"isolation", n.ID, fmt.Sprintf("%s requires dedicated nodes but shares %s", t, n.ID), t})
			}
		}
	}
	for _, in := range c.Instances() {
		if _, ok := c.Assign[in.Key]; !ok {
			out = append(out, Violation{"unplaced", in.Key, in.Key + " has no node that fits", ""})
		}
	}
	for _, w := range c.Workloads {
		zones := map[string]bool{}
		for r := 0; r < w.Replicas; r++ {
			if nid, ok := c.Assign[ikey(w.ID(), r)]; ok && !w.Paused {
				zones[c.Node(nid).Zone] = true
			}
		}
		if !w.Paused && w.Replicas > 1 && len(zones) == 1 && len(zonesUp) > 1 {
			out = append(out, Violation{"one-zone", w.ID(), w.ID() + " has all replicas in one zone", ""})
		}
	}
	sort.SliceStable(out, func(a, b int) bool {
		if out[a].Kind != out[b].Kind {
			return out[a].Kind < out[b].Kind
		}
		return out[a].Subject < out[b].Subject
	})
	return out
}

func nodeInsts(c *Cluster, id string) []string {
	var out []string
	for k, n := range c.Assign {
		if n == id {
			out = append(out, k)
		}
	}
	sort.Strings(out)
	return out
}

// Headroom lists the nodes whose loss would leave an instance with nowhere to run.
func (c *Cluster) Headroom() []string {
	unsafe := []string{}
	for _, n := range c.Nodes {
		if !n.Up {
			continue
		}
		t := c.Clone()
		t.Node(n.ID).Up = false
		t.Place()
		for _, v := range t.Check() {
			if v.Kind == "unplaced" {
				unsafe = append(unsafe, n.ID)
				break
			}
		}
	}
	return unsafe
}

type Move struct {
	Instance string `json:"instance"`
	From     string `json:"from"`
	To       string `json:"to"`
}

type Diff struct {
	Moved   []Move `json:"moved"`
	Started int    `json:"started"`
	Stopped int    `json:"stopped"`
}

func (d Diff) Blast() int { return len(d.Moved) + d.Started + d.Stopped }

func Compare(before, after *Cluster) Diff {
	d := Diff{Moved: []Move{}}
	for k, to := range after.Assign {
		from, ok := before.Assign[k]
		switch {
		case !ok:
			d.Started++
		case from != to:
			d.Moved = append(d.Moved, Move{k, from, to})
		}
	}
	for k := range before.Assign {
		if _, ok := after.Assign[k]; !ok {
			d.Stopped++
		}
	}
	sort.Slice(d.Moved, func(a, b int) bool { return d.Moved[a].Instance < d.Moved[b].Instance })
	return d
}
