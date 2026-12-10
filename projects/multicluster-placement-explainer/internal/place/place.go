// Package place decides which clusters a service runs on and records the reason for every cluster.
package place

import (
	"errors"
	"fmt"
	"math"
	"slices"
	"sort"
	"strings"
)

// Ceiling is the share of a cluster's CPU or memory that may be requested after placement.
const Ceiling = 0.80

type Cluster struct {
	ID         string         `json:"id"`
	Cloud      string         `json:"cloud"`
	Region     string         `json:"region"`
	Geo        string         `json:"geo"`
	Zones      int            `json:"zones"`
	Minor      int            `json:"k8sMinor"`
	PCI        bool           `json:"pci"`
	CPU        float64        `json:"cpu"`
	CPUUsed    float64        `json:"cpuUsed"`
	MemGi      float64        `json:"memGi"`
	MemUsed    float64        `json:"memUsedGi"`
	GPU        int            `json:"gpu"`
	GPUUsed    int            `json:"gpuUsed"`
	CostCPU    float64        `json:"costPerCpuHour"`
	Latency    map[string]int `json:"latencyMs"`
	Datastores []string       `json:"datastores"`
	Down       bool           `json:"down"`
}

type Service struct {
	Name       string  `json:"name"`
	Team       string  `json:"team"`
	Replicas   int     `json:"replicas"`
	CPU        float64 `json:"cpu"`
	MemGi      float64 `json:"memGi"`
	GPU        int     `json:"gpu"`
	Clusters   int     `json:"clusters"`
	Users      string  `json:"users"`
	MaxLatency int     `json:"maxLatencyMs"`
	Residency  string  `json:"residency"`
	PCI        bool    `json:"pci"`
	MinZones   int     `json:"minZones"`
	MinMinor   int     `json:"minK8sMinor"`
	Datastore  string  `json:"datastore"`
}

type Reason struct {
	Rule   string `json:"rule"`
	Detail string `json:"detail"`
}

type Part struct {
	Name   string  `json:"name"`
	Points float64 `json:"points"`
	Max    float64 `json:"max"`
	Detail string  `json:"detail"`
}

type Verdict struct {
	Cluster  string   `json:"cluster"`
	Cloud    string   `json:"cloud"`
	Chosen   bool     `json:"chosen"`
	Eligible bool     `json:"eligible"`
	Score    float64  `json:"score"`
	Parts    []Part   `json:"parts,omitempty"`
	Blocked  []Reason `json:"blocked,omitempty"`
	Why      string   `json:"why"`
}

type Decision struct {
	Service    string    `json:"service"`
	Placed     bool      `json:"placed"`
	PerCluster int       `json:"replicasPerCluster"`
	Chosen     []string  `json:"chosen"`
	Verdicts   []Verdict `json:"verdicts"`
	Summary    string    `json:"summary"`
	Fixes      []string  `json:"fixes,omitempty"`
	HourlyUSD  float64   `json:"hourlyUsd"`
}

// PerCluster sizes each copy so that losing one cluster still leaves all requested replicas running.
func PerCluster(s Service) int {
	if s.Clusters <= 1 {
		return s.Replicas
	}
	return int(math.Ceil(float64(s.Replicas) / float64(s.Clusters-1)))
}

func Check(s Service) error {
	switch {
	case strings.TrimSpace(s.Name) == "" || len(s.Name) > 60:
		return errors.New("name must be 1 to 60 characters")
	case s.Replicas < 1 || s.Replicas > 500:
		return errors.New("replicas must be 1 to 500")
	case !(s.CPU >= 0.1 && s.CPU <= 64):
		return errors.New("cpu per replica must be 0.1 to 64")
	case !(s.MemGi >= 0.1 && s.MemGi <= 512):
		return errors.New("memory per replica must be 0.1 to 512 GiB")
	case s.GPU < 0 || s.GPU > 8:
		return errors.New("gpu per replica must be 0 to 8")
	case s.Clusters < 1 || s.Clusters > 4:
		return errors.New("clusters must be 1 to 4")
	case s.MaxLatency < 1 || s.MaxLatency > 2000:
		return errors.New("latency budget must be 1 to 2000 ms")
	}
	if _, ok := userRegions[s.Users]; !ok {
		return errors.New("unknown user region")
	}
	return nil
}

func blockers(s Service, c Cluster, n int) []Reason {
	var r []Reason
	add := func(rule, format string, a ...any) { r = append(r, Reason{rule, fmt.Sprintf(format, a...)}) }
	if c.Down {
		add("cluster health", "the cluster is drained")
	}
	if s.Residency != "" && c.Geo != s.Residency {
		add("data residency", "data must stay in %s; this cluster is in %s", strings.ToUpper(s.Residency), strings.ToUpper(c.Geo))
	}
	if s.PCI && !c.PCI {
		add("compliance", "the service handles card data and this cluster is not in PCI scope")
	}
	if c.Minor < s.MinMinor {
		add("kubernetes version", "needs 1.%d or newer; cluster runs 1.%d", s.MinMinor, c.Minor)
	}
	if c.Zones < s.MinZones {
		add("zones", "needs %d zones; cluster has %d", s.MinZones, c.Zones)
	}
	if l := c.Latency[s.Users]; l > s.MaxLatency {
		add("latency", "%d ms to users in %s, over the %d ms budget", l, s.Users, s.MaxLatency)
	}
	if need, free := s.GPU*n, c.GPU-c.GPUUsed; need > free {
		add("gpu", "needs %d GPUs; %d free", need, free)
	}
	if need, free := s.CPU*float64(n), c.CPU*Ceiling-c.CPUUsed; need > free {
		add("cpu", "needs %.0f vCPU; %.0f free under the %.0f%% ceiling", need, math.Max(free, 0), Ceiling*100)
	}
	if need, free := s.MemGi*float64(n), c.MemGi*Ceiling-c.MemUsed; need > free {
		add("memory", "needs %.0f GiB; %.0f free under the %.0f%% ceiling", need, math.Max(free, 0), Ceiling*100)
	}
	return r
}

func score(s Service, c Cluster, n int) (float64, []Part) {
	lat := c.Latency[s.Users]
	after := (c.CPUUsed + s.CPU*float64(n)) / c.CPU
	local := s.Datastore == "" || slices.Contains(c.Datastores, s.Datastore)
	dsDetail, dsPts := "no datastore dependency", 15.0
	if s.Datastore != "" {
		if local {
			dsDetail = s.Datastore + " runs next to this cluster"
		} else {
			dsDetail, dsPts = s.Datastore+" is in another region", 0
		}
	}
	parts := []Part{
		{"latency", round(40 * clamp(1-float64(lat)/float64(s.MaxLatency))), 40, fmt.Sprintf("%d ms of a %d ms budget", lat, s.MaxLatency)},
		{"headroom", round(25 * clamp((Ceiling-after)/Ceiling*2)), 25, fmt.Sprintf("CPU %.0f%% requested after placement", after*100)},
		{"cost", round(20 * clamp((0.060-c.CostCPU)/0.030)), 20, fmt.Sprintf("$%.3f per vCPU hour", c.CostCPU)},
		{"datastore", dsPts, 15, dsDetail},
	}
	total := 0.0
	for _, p := range parts {
		total += p.Points
	}
	return round(total), parts
}

func clamp(v float64) float64 { return math.Min(1, math.Max(0, v)) }
func round(v float64) float64 { return math.Round(v*10) / 10 }

// Decide filters every cluster, scores the survivors and picks the best, one per region where it can.
func Decide(s Service, fleet []Cluster) Decision {
	d := decide(s, fleet)
	if !d.Placed {
		d.Fixes = fixes(s, fleet)
	}
	return d
}

func decide(s Service, fleet []Cluster) Decision {
	n := PerCluster(s)
	d := Decision{Service: s.Name, PerCluster: n, Chosen: []string{}}
	region := map[string]string{}
	for _, c := range fleet {
		region[c.ID] = c.Region
		v := Verdict{Cluster: c.ID, Cloud: c.Cloud, Blocked: blockers(s, c, n)}
		v.Eligible = len(v.Blocked) == 0
		if v.Eligible {
			v.Score, v.Parts = score(s, c, n)
		}
		d.Verdicts = append(d.Verdicts, v)
	}
	sort.SliceStable(d.Verdicts, func(i, j int) bool {
		a, b := d.Verdicts[i], d.Verdicts[j]
		if a.Eligible != b.Eligible {
			return a.Eligible
		}
		if a.Score != b.Score {
			return a.Score > b.Score
		}
		return a.Cluster < b.Cluster
	})
	used := map[string]string{}
	pick := func(distinct bool) {
		for i := range d.Verdicts {
			v := &d.Verdicts[i]
			if len(d.Chosen) == s.Clusters || !v.Eligible || v.Chosen || (distinct && used[region[v.Cluster]] != "") {
				continue
			}
			v.Chosen = true
			used[region[v.Cluster]] = v.Cluster
			d.Chosen = append(d.Chosen, v.Cluster)
		}
	}
	pick(true)
	pick(false)
	d.Placed = len(d.Chosen) == s.Clusters
	lowest := math.Inf(1)
	for _, v := range d.Verdicts {
		if v.Chosen {
			lowest = math.Min(lowest, v.Score)
		}
	}
	for i := range d.Verdicts {
		v := &d.Verdicts[i]
		switch {
		case v.Chosen:
			v.Why = fmt.Sprintf("Chosen with %.1f of 100. Strongest: %s.", v.Score, best(v.Parts))
		case !v.Eligible:
			v.Why = "Ruled out: " + v.Blocked[0].Detail + "."
		case used[region[v.Cluster]] != "" && v.Score > lowest:
			v.Why = fmt.Sprintf("Scored %.1f but shares a region with %s; a regional outage would take both.", v.Score, used[region[v.Cluster]])
		default:
			v.Why = fmt.Sprintf("Fits, but scored %.1f against %.1f for the weakest chosen cluster. Weakest: %s.", v.Score, lowest, worst(v.Parts))
		}
	}
	for _, id := range d.Chosen {
		for _, c := range fleet {
			if c.ID == id {
				d.HourlyUSD += c.CostCPU * s.CPU * float64(n)
			}
		}
	}
	d.HourlyUSD = math.Round(d.HourlyUSD*100) / 100
	if d.Placed {
		d.Summary = fmt.Sprintf("%s runs on %s, %d replicas in each.", s.Name, list(d.Chosen), n)
	} else {
		d.Summary = fmt.Sprintf("%s cannot be placed: clusters needed %d, clusters that qualify %d.", s.Name, s.Clusters, len(d.Chosen))
		for i := range d.Verdicts {
			d.Verdicts[i].Chosen = false
		}
		d.Chosen, d.HourlyUSD = []string{}, 0
	}
	return d
}

func best(p []Part) string {
	b := p[0]
	for _, x := range p[1:] {
		if x.Points/x.Max > b.Points/b.Max {
			b = x
		}
	}
	return b.Name + " (" + b.Detail + ")"
}

func worst(p []Part) string {
	w := p[0]
	for _, x := range p[1:] {
		if x.Max-x.Points > w.Max-w.Points {
			w = x
		}
	}
	return w.Name + " (" + w.Detail + ")"
}

// fixes tries one change at a time and keeps only those that make the service placeable.
func fixes(s Service, fleet []Cluster) []string {
	var out []string
	try := func(label string, change func(*Service)) bool {
		t := s
		change(&t)
		d := decide(t, fleet)
		if d.Placed {
			out = append(out, fmt.Sprintf("%s: then it runs on %s.", label, list(d.Chosen)))
		}
		return d.Placed
	}
	if s.Clusters > 1 {
		try(fmt.Sprintf("Spread over %d clusters instead of %d", s.Clusters+1, s.Clusters), func(t *Service) {
			if t.Clusters < 4 {
				t.Clusters++
			}
		})
		try(fmt.Sprintf("Reduce clusters from %d to %d (less failure cover)", s.Clusters, s.Clusters-1), func(t *Service) { t.Clusters-- })
	}
	for _, pct := range []int{75, 50, 25} {
		r := s.Replicas * pct / 100
		if r >= 1 && r < s.Replicas && try(fmt.Sprintf("Lower replicas from %d to %d", s.Replicas, r), func(t *Service) { t.Replicas = r }) {
			break
		}
	}
	for _, ms := range []int{s.MaxLatency * 3 / 2, s.MaxLatency * 2, s.MaxLatency * 3} {
		if try(fmt.Sprintf("Raise the latency budget from %d ms to %d ms", s.MaxLatency, ms), func(t *Service) { t.MaxLatency = ms }) {
			break
		}
	}
	if s.MinZones > 2 {
		try(fmt.Sprintf("Accept 2 zones instead of %d", s.MinZones), func(t *Service) { t.MinZones = 2 })
	}
	return out
}

// Facts is the only material a model may use when it explains one cluster's verdict.
func Facts(s Service, d Decision, cluster string) (string, bool) {
	for _, v := range d.Verdicts {
		if v.Cluster != cluster {
			continue
		}
		var b strings.Builder
		fmt.Fprintf(&b, "Service: %s. %s\nCluster asked about: %s (%s)\nVerdict: %s\n", s.Name, d.Summary, v.Cluster, v.Cloud, v.Why)
		for _, r := range v.Blocked {
			fmt.Fprintf(&b, "Blocked by %s: %s\n", r.Rule, r.Detail)
		}
		for _, p := range v.Parts {
			fmt.Fprintf(&b, "Score %s %.1f of %.0f: %s\n", p.Name, p.Points, p.Max, p.Detail)
		}
		for _, f := range d.Fixes {
			fmt.Fprintf(&b, "Checked fix: %s\n", f)
		}
		return b.String(), true
	}
	return "", false
}

func list(ids []string) string {
	if len(ids) < 2 {
		return strings.Join(ids, "")
	}
	return strings.Join(ids[:len(ids)-1], ", ") + " and " + ids[len(ids)-1]
}
