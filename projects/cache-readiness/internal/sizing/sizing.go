// Package sizing turns a workload into shards, replicas and nodes, with the
// arithmetic shown. It states no prices.
package sizing

import (
	"errors"
	"fmt"
	"math"
)

const NodeSource = "https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheNodes.SupportedTypes.html"

// MaxNodes is the most nodes one ElastiCache cluster can have, after a quota increase.
const MaxNodes = 500

// Nodes are memory sizes from AWS's list of supported node types, read 2026-12-22.
var Nodes = []Node{{"cache.m7g.large", 6.38}, {"cache.r7g.large", 13.07}, {"cache.r7g.xlarge", 26.32}, {"cache.r7g.2xlarge", 52.82}, {"cache.r7g.4xlarge", 105.81}}

type Node struct {
	Name string  `json:"name"`
	GiB  float64 `json:"memory_gib"`
}

type Input struct {
	PeakRPS       float64 `json:"peak_rps"`
	CmdsPerReq    float64 `json:"commands_per_request"`
	Records       float64 `json:"long_lived_records"`
	RecordBytes   float64 `json:"bytes_per_record"`
	ShortKeys     float64 `json:"short_lived_keys"`
	ShortBytes    float64 `json:"bytes_per_short_key"`
	GrowthMonthly float64 `json:"growth_percent_per_month"`
	Months        float64 `json:"months"`
	ReservedPct   float64 `json:"reserved_memory_percent"`
	Headroom      float64 `json:"max_fill_percent"`
	ShardOps      float64 `json:"ops_per_second_per_shard"`
	Replicas      int     `json:"replicas_per_shard"`
	Zones         int     `json:"zones"`
	NodeType      string  `json:"node_type"`
}

func Default() Input {
	return Input{PeakRPS: 5000, CmdsPerReq: 5, Records: 20e6, RecordBytes: 260, ShortKeys: 15e6, ShortBytes: 140, GrowthMonthly: 4, Months: 12,
		ReservedPct: 25, Headroom: 80, ShardOps: 50000, Replicas: 1, Zones: 3, NodeType: "cache.r7g.large"}
}

type Step struct {
	Name    string `json:"name"`
	Formula string `json:"formula"`
	Value   string `json:"value"`
}

type Option struct {
	Node   string `json:"node_type"`
	Shards int    `json:"shards"`
	Nodes  int    `json:"nodes"`
}

type Result struct {
	Shards   int      `json:"shards"`
	Replicas int      `json:"replicas_per_shard"`
	Nodes    int      `json:"nodes"`
	BoundBy  string   `json:"bound_by"`
	Steps    []Step   `json:"steps"`
	ZoneLoss []string `json:"zone_loss"`
	Options  []Option `json:"options"`
}

func Compute(in Input) (Result, error) {
	var r Result
	var node Node
	for _, n := range Nodes {
		if n.Name == in.NodeType {
			node = n
		}
	}
	for _, v := range []float64{in.PeakRPS, in.CmdsPerReq, in.Records, in.RecordBytes, in.ShortKeys, in.ShortBytes, in.GrowthMonthly, in.Months} {
		if v < 0 || v > 1e13 || math.IsNaN(v) {
			return r, errors.New("inputs must be between 0 and 1e13")
		}
	}
	if node.Name == "" || in.ReservedPct < 0 || in.ReservedPct >= 90 || in.Headroom < 10 || in.Headroom > 100 || in.ShardOps < 1 ||
		in.Replicas < 0 || in.Replicas > 5 || in.Zones < 1 || in.Zones > 6 || in.Months > 120 || in.GrowthMonthly > 100 {
		return r, errors.New("unknown node type, or a setting out of range")
	}
	gib := func(b float64) float64 { return b / (1 << 30) }
	data := (in.Records*in.RecordBytes + in.ShortKeys*in.ShortBytes) * math.Pow(1+in.GrowthMonthly/100, in.Months)
	perShard := func(n Node) float64 { return n.GiB * (1 - in.ReservedPct/100) * in.Headroom / 100 }
	ops := in.PeakRPS * in.CmdsPerReq
	byOps := int(math.Ceil(ops / (in.ShardOps * in.Headroom / 100)))
	need := func(n Node) int { return max(1, byOps, int(math.Ceil(gib(data)/perShard(n)))) }
	if n := math.Max(math.Ceil(ops/(in.ShardOps*in.Headroom/100)), math.Ceil(gib(data)/perShard(node))) * float64(1+in.Replicas); n > MaxNodes {
		return r, fmt.Errorf("that needs %.0f nodes, and one ElastiCache cluster can have at most %d nodes: choose a larger node type, or split the workload over several clusters", n, MaxNodes)
	}
	byMem := int(math.Ceil(gib(data) / perShard(node)))
	r.Shards, r.Replicas = need(node), in.Replicas
	r.Nodes = r.Shards * (1 + in.Replicas)
	r.BoundBy = "memory"
	if byOps >= byMem {
		r.BoundBy = "throughput"
	}
	r.Steps = []Step{
		{"Data at the horizon", "(records x bytes + short keys x bytes) x (1 + growth)^months", fmt.Sprintf("%.1f GiB", gib(data))},
		{"Usable memory per shard", "node memory x (1 - reserved) x max fill", fmt.Sprintf("%.1f GiB of %.2f GiB", perShard(node), node.GiB)},
		{"Shards for memory", "ceil(data / usable per shard)", fmt.Sprint(byMem)},
		{"Commands at peak", "peak requests x commands per request", fmt.Sprintf("%.0f /s", ops)},
		{"Shards for throughput", "ceil(commands / (per-shard ops x max fill))", fmt.Sprint(byOps)},
		{"Shards", "the larger of the two, at least 1", fmt.Sprint(r.Shards)},
		{"Nodes", "shards x (1 + replicas)", fmt.Sprint(r.Nodes)},
	}
	switch {
	case in.Replicas == 0:
		r.ZoneLoss = []string{"No replicas: losing a zone loses the data of every shard in it."}
	case in.Zones < 2:
		r.ZoneLoss = []string{"One zone: replicas protect against a node, not against the zone."}
	default:
		per := int(math.Ceil(float64(r.Shards) / float64(in.Zones)))
		r.ZoneLoss = []string{
			fmt.Sprintf("With primaries spread evenly, up to %d of %d shards lose their primary at once and fail over together.", per, r.Shards),
			"Those shards run without a spare until the zone or a replacement node is back.",
		}
		if left := r.Shards - per; left < r.Shards/2+1 {
			are := "primaries left are"
			if left == 1 {
				are = "primary left is"
			}
			r.ZoneLoss = append(r.ZoneLoss, fmt.Sprintf("Self-managed Redis Cluster: %d %s not a majority of %d, so no failover can be voted. Use more shards or zones. Check how your managed service handles this.", left, are, r.Shards))
		}
	}
	for _, n := range Nodes {
		if s := need(n); s*(1+in.Replicas) <= MaxNodes {
			r.Options = append(r.Options, Option{n.Name, s, s * (1 + in.Replicas)})
		}
	}
	return r, nil
}
