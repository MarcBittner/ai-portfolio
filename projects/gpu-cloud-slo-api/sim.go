package main

import (
	"math/rand"
	"sort"
)

const (
	bucketMin = 5
	days      = 30
	buckets   = days * 24 * 60 / bucketMin
	pools     = 4
	perPool   = 8
	nodes     = pools * perPool
)

// Signal is one thing the platform already emits.
type Signal struct {
	ID     string `json:"id"`
	Source string `json:"source"`
	Name   string `json:"name"`
	SLI    string `json:"sli"`

	real, benign, maxLen int
}

var sliNames = []struct{ ID, Name string }{
	{"node", "Node ready to run jobs"},
	{"gpu", "GPU and NVLink healthy"},
	{"fabric", "InfiniBand fabric healthy"},
}

var signals = []Signal{
	{ID: "k8s_node_not_ready", Source: "Kubernetes", Name: "Node NotReady", SLI: "node", real: 9, benign: 2},
	{ID: "bmc_gpu_temp_critical", Source: "BMC (Redfish)", Name: "GPU temperature critical", SLI: "node", real: 6, benign: 1},
	{ID: "k8s_pod_restarts", Source: "Kubernetes", Name: "System pod restarting", SLI: "node", real: 1, benign: 140, maxLen: 6},
	{ID: "bmc_psu_redundancy", Source: "BMC (Redfish)", Name: "Power supply redundancy lost", SLI: "node", real: 0, benign: 14, maxLen: 96},
	{ID: "dcgm_xid", Source: "NVIDIA DCGM", Name: "GPU XID error", SLI: "gpu", real: 9, benign: 2},
	{ID: "nvlink_crc", Source: "NVLink", Name: "CRC error rate rising", SLI: "gpu", real: 8, benign: 3},
	{ID: "dcgm_ecc_corrected", Source: "NVIDIA DCGM", Name: "Corrected ECC error", SLI: "gpu", real: 1, benign: 110, maxLen: 8},
	{ID: "dcgm_util_low", Source: "NVIDIA DCGM", Name: "GPU utilization low", SLI: "gpu", real: 1, benign: 90, maxLen: 24},
	{ID: "ib_link_downed", Source: "InfiniBand", Name: "Port link downed", SLI: "fabric", real: 8, benign: 1},
	{ID: "ufm_link_flap", Source: "UFM", Name: "Link flapping", SLI: "fabric", real: 7, benign: 3},
	{ID: "ib_symbol_errors", Source: "InfiniBand", Name: "Symbol error counter up", SLI: "fabric", real: 2, benign: 70, maxLen: 10},
	{ID: "ufm_congestion", Source: "UFM", Name: "Congestion warning", SLI: "fabric", real: 0, benign: 120, maxLen: 12},
}

// Episode is one continuous firing of a signal on a node; End is exclusive.
type Episode struct {
	Signal string `json:"signal"`
	Node   int    `json:"node"`
	Start  int    `json:"start"`
	End    int    `json:"end"`
}

// Impact is time in which users' jobs on a node actually failed or stalled.
type Impact struct {
	ID    int    `json:"id"`
	SLI   string `json:"sli"`
	Node  int    `json:"node"`
	Start int    `json:"start"`
	End   int    `json:"end"`
}

type Fleet struct {
	Episodes []Episode
	Impacts  []Impact
}

// Simulate builds 30 days of invented telemetry. The same seed gives the same month.
func Simulate(seed int64) Fleet {
	r := rand.New(rand.NewSource(seed))
	var f Fleet
	span := func() int { return 12 + r.Intn(buckets-200) }
	for _, s := range signals {
		for i := 0; i < s.real; i++ {
			node, start := r.Intn(nodes), span()
			lead, dur := 1+r.Intn(8), 12+r.Intn(48)
			f.Episodes = append(f.Episodes, Episode{s.ID, node, start, start + lead + dur})
			f.Impacts = append(f.Impacts, Impact{SLI: s.SLI, Node: node, Start: start + lead, End: start + lead + dur})
		}
		longest := s.maxLen
		if longest == 0 {
			longest = 4
		}
		for i := 0; i < s.benign; i++ {
			start := span()
			f.Episodes = append(f.Episodes, Episode{s.ID, r.Intn(nodes), start, start + 1 + r.Intn(longest)})
		}
	}
	// Failures that no signal warns about.
	for _, s := range sliNames {
		f.Impacts = append(f.Impacts, Impact{SLI: s.ID, Node: r.Intn(nodes), Start: span()})
		f.Impacts[len(f.Impacts)-1].End = f.Impacts[len(f.Impacts)-1].Start + 4 + r.Intn(8)
	}
	sort.SliceStable(f.Impacts, func(i, j int) bool { return f.Impacts[i].Start < f.Impacts[j].Start })
	for i := range f.Impacts {
		f.Impacts[i].ID = i + 1
	}
	sort.SliceStable(f.Episodes, func(i, j int) bool { return f.Episodes[i].Start < f.Episodes[j].Start })
	return f
}
