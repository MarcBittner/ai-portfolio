package fleet

import (
	"math"

	"multi-provider-gpu-fleet-console/internal/authz"
	"multi-provider-gpu-fleet-console/internal/kube"
)

type NodeView struct {
	Name    string    `json:"name"`
	State   string    `json:"state"`
	Job     string    `json:"job,omitempty"`
	Team    string    `json:"team,omitempty"`
	UtilNow float64   `json:"utilNow"`
	IdleFor int       `json:"idleFor"`
	Why     string    `json:"why,omitempty"`
	Hours   int       `json:"offerHours,omitempty"`
	Trend   []float64 `json:"trend"`
}

type ClusterView struct {
	Cluster
	Nodes       []NodeView `json:"nodes"`
	GPUs        int        `json:"gpus"`
	IdleGPUs    int        `json:"idleGpus"`
	Utilization float64    `json:"utilization"`
	WeekSpend   *float64   `json:"weekSpend,omitempty"`
	IdleSpend   *float64   `json:"idleSpend,omitempty"`
}

func idleStreak(i *nodeInfo) int {
	n := 0
	for n < HistoryHours && i.Util[n] < idleUtil {
		n++
	}
	return n
}

// eligibility says whether a node can be sold, for how long, and if not, why.
func eligibility(c *Cluster, n kube.Node, i *nodeInfo) (state string, hours int, why string) {
	switch {
	case n.Leased():
		return "leased", 0, "rented out through the marketplace"
	case !n.Ready():
		return "broken", 0, "node is not ready"
	case n.Spec.Unschedulable:
		return "cordoned", 0, "cordoned by an operator"
	case i.Job != "" && idleStreak(i) >= 3:
		return "stalled", 0, "a job holds the GPUs but they are doing nothing"
	case i.Job != "":
		return "busy", 0, ""
	case idleStreak(i) < 6:
		return "free", 0, "idle for under 6 hours"
	case c.Restricted:
		return "idle", 0, "kept off the marketplace: this site holds restricted data"
	}
	hours = 72
	if i.ReservedIn > 0 {
		hours = i.ReservedIn - 1
		why = "a booked job needs it later, so the offer ends 1 hour before"
	}
	if hours < 4 {
		return "idle", 0, "booked again too soon to sell"
	}
	return "sellable", hours, why
}

func (w *World) view(p authz.Person, c *Cluster) (ClusterView, error) {
	nodes, err := w.client(c).Nodes()
	if err != nil {
		return ClusterView{}, err
	}
	v := ClusterView{Cluster: *c}
	var used, spend, idle float64
	for _, n := range nodes {
		i := c.nodes[n.Metadata.Name]
		state, hours, why := eligibility(c, n, i)
		nv := NodeView{Name: n.Metadata.Name, State: state, Job: i.Job, Team: i.Team, UtilNow: i.Util[0], IdleFor: idleStreak(i), Why: why, Hours: hours}
		// 24 four-hour buckets, oldest first
		for b := 23; b >= 0; b-- {
			s := 0.0
			for h := b * 4; h < b*4+4; h++ {
				s += i.Util[h]
			}
			nv.Trend = append(nv.Trend, math.Round(s/4))
		}
		v.Nodes = append(v.Nodes, nv)
		v.GPUs += n.GPUs()
		if state == "idle" || state == "sellable" || state == "free" || state == "stalled" {
			v.IdleGPUs += n.GPUs()
		}
		for _, u := range i.Util {
			used += u
			spend += float64(n.GPUs()) * c.PaidRate
			if u < idleUtil {
				idle += float64(n.GPUs()) * c.PaidRate
			}
		}
	}
	v.Utilization = math.Round(used / float64(len(nodes)*HistoryHours))
	if authz.Allowed(p, authz.ViewSpend) {
		spend, idle = math.Round(spend), math.Round(idle)
		v.WeekSpend, v.IdleSpend = &spend, &idle
	}
	return v, nil
}

type State struct {
	Clusters []ClusterView `json:"clusters"`
	Datasets []Dataset     `json:"datasets"`
	Offers   []Offer       `json:"offers"`
	Jobs     []Job         `json:"jobs"`
	Pages    []Page        `json:"pages"`
	RawCount int           `json:"rawAlerts"`
	Audit    []Audit       `json:"audit"`
	Calls    []kube.Call   `json:"kubeCalls"`
}

// Snapshot is everything the signed-in person may see.
func (w *World) Snapshot(p authz.Person) (State, error) {
	w.mu.Lock()
	defer w.mu.Unlock()
	s := State{Clusters: []ClusterView{}, Offers: []Offer{}, Jobs: []Job{}, Audit: []Audit{}, Calls: []kube.Call{}}
	if err := w.require(p, authz.ViewFleet, "fleet"); err != nil {
		return s, err
	}
	for _, c := range w.mine(p) {
		v, err := w.view(p, c)
		if err != nil {
			return s, err
		}
		s.Clusters = append(s.Clusters, v)
	}
	s.Datasets = w.datasets[p.Org]
	for _, o := range w.offers {
		if o.org == p.Org {
			c := *o
			if !authz.Allowed(p, authz.ViewSpend) {
				c.Earns = 0
			}
			s.Offers = append(s.Offers, c)
		}
	}
	for _, j := range w.jobs {
		if j.org == p.Org {
			s.Jobs = append(s.Jobs, j)
		}
	}
	s.Pages, s.RawCount = w.pages(p.Org)
	if authz.Allowed(p, authz.ReadAudit) {
		for _, a := range w.audit {
			if a.Org == p.Org {
				s.Audit = append(s.Audit, a)
			}
		}
	}
	for _, c := range w.calls {
		if c.org == p.Org {
			s.Calls = append(s.Calls, c.call)
		}
	}
	return s, nil
}
