package place

import "slices"

var userRegions = map[string]bool{"us-east": true, "us-west": true, "europe": true}

func ms(east, west, eu int) map[string]int {
	return map[string]int{"us-east": east, "us-west": west, "europe": eu}
}

// Fleet returns a fresh copy of the synthetic fleet.
func Fleet() []Cluster {
	return []Cluster{
		{ID: "eks-use1-a", Cloud: "AWS", Region: "us-east-1", Geo: "us", Zones: 3, Minor: 31, PCI: true, CPU: 2000, CPUUsed: 1180, MemGi: 8000, MemUsed: 4300, CostCPU: 0.045, Latency: ms(12, 68, 90), Datastores: []string{"posts-postgres", "payments-postgres"}},
		{ID: "eks-use1-b", Cloud: "AWS", Region: "us-east-1", Geo: "us", Zones: 3, Minor: 30, CPU: 1600, CPUUsed: 610, MemGi: 6400, MemUsed: 2500, CostCPU: 0.042, Latency: ms(13, 70, 92), Datastores: []string{"posts-postgres"}},
		{ID: "gke-usc1", Cloud: "GCP", Region: "us-central1", Geo: "us", Zones: 3, Minor: 31, PCI: true, CPU: 1800, CPUUsed: 700, MemGi: 7200, MemUsed: 3100, GPU: 48, GPUUsed: 20, CostCPU: 0.039, Latency: ms(32, 45, 108), Datastores: []string{"feature-store"}},
		{ID: "eks-usw2", Cloud: "AWS", Region: "us-west-2", Geo: "us", Zones: 3, Minor: 31, PCI: true, CPU: 1400, CPUUsed: 760, MemGi: 5600, MemUsed: 2900, GPU: 32, GPUUsed: 8, CostCPU: 0.046, Latency: ms(66, 14, 140), Datastores: []string{"feature-store", "payments-postgres"}},
		{ID: "gke-usw1", Cloud: "GCP", Region: "us-west1", Geo: "us", Zones: 2, Minor: 29, CPU: 900, CPUUsed: 300, MemGi: 3600, MemUsed: 1200, CostCPU: 0.036, Latency: ms(70, 11, 145)},
		{ID: "gke-euw4", Cloud: "GCP", Region: "europe-west4", Geo: "eu", Zones: 3, Minor: 31, PCI: true, CPU: 1000, CPUUsed: 520, MemGi: 4000, MemUsed: 1900, GPU: 8, GPUUsed: 6, CostCPU: 0.044, Latency: ms(88, 142, 14), Datastores: []string{"eu-messages-postgres"}},
		{ID: "eks-euc1", Cloud: "AWS", Region: "eu-central-1", Geo: "eu", Zones: 3, Minor: 30, CPU: 800, CPUUsed: 310, MemGi: 3200, MemUsed: 1300, CostCPU: 0.049, Latency: ms(95, 155, 18)},
	}
}

func Samples() []Service {
	return []Service{
		{Name: "comment-api", Team: "conversations", Replicas: 60, CPU: 2, MemGi: 4, Clusters: 3, Users: "us-east", MaxLatency: 80, MinZones: 3, MinMinor: 30, Datastore: "posts-postgres"},
		{Name: "ads-billing", Team: "monetization", Replicas: 24, CPU: 2, MemGi: 8, Clusters: 2, Users: "us-east", MaxLatency: 90, PCI: true, MinZones: 3, MinMinor: 30, Datastore: "payments-postgres"},
		{Name: "eu-messages", Team: "chat", Replicas: 20, CPU: 4, MemGi: 8, Clusters: 2, Users: "europe", MaxLatency: 40, Residency: "eu", MinZones: 3, MinMinor: 30, Datastore: "eu-messages-postgres"},
		{Name: "feed-ranker", Team: "relevance", Replicas: 20, CPU: 8, MemGi: 32, GPU: 1, Clusters: 2, Users: "us-west", MaxLatency: 60, MinZones: 3, MinMinor: 31, Datastore: "feature-store"},
	}
}

// With returns the fleet with the named clusters drained.
func With(down []string) []Cluster {
	f := Fleet()
	for i := range f {
		f[i].Down = slices.Contains(down, f[i].ID)
	}
	return f
}

type Move struct {
	Service string   `json:"service"`
	Before  []string `json:"before"`
	After   []string `json:"after"`
	Moved   bool     `json:"moved"`
	Placed  bool     `json:"placed"`
	Note    string   `json:"note"`
}

// reserve books a decision's capacity so the next service sees it.
func reserve(f []Cluster, s Service, d Decision) {
	for i := range f {
		if slices.Contains(d.Chosen, f[i].ID) {
			f[i].CPUUsed += s.CPU * float64(d.PerCluster)
			f[i].MemUsed += s.MemGi * float64(d.PerCluster)
			f[i].GPUUsed += s.GPU * d.PerCluster
		}
	}
}

// Drain places every service before and after losing one cluster, booking capacity as it goes.
func Drain(services []Service, cluster string) []Move {
	before, after := Fleet(), With([]string{cluster})
	var out []Move
	for _, s := range services {
		a, b := Decide(s, before), Decide(s, after)
		reserve(before, s, a)
		reserve(after, s, b)
		x, y := slices.Clone(a.Chosen), slices.Clone(b.Chosen)
		slices.Sort(x)
		slices.Sort(y)
		m := Move{Service: s.Name, Before: x, After: y, Moved: !slices.Equal(x, y), Placed: b.Placed, Note: b.Summary}
		if !b.Placed && len(b.Fixes) > 0 {
			m.Note += " " + b.Fixes[0]
		}
		out = append(out, m)
	}
	return out
}
