// Package scale is the reconcile loop: each minute it compares observed query latency on a
// search cluster's data nodes with the policy and decides to add nodes, drain one, hold, or report that it cannot act.
package scale

import (
	"errors"
	"fmt"
	"math"
)

// Index is the data the nodes hold: every primary shard has Replicas extra copies, each on a different node.
type Index struct {
	Name      string  `json:"name"`
	Primaries int     `json:"primaries"`
	Replicas  int     `json:"replicas"`
	ShardGB   float64 `json:"shard_gb"`
}

// Node is the per-node hardware and query cost model.
type Node struct {
	CapacityQPS  float64 `json:"capacity_qps"`
	BaseP95Ms    float64 `json:"base_p95_ms"`
	DiskGB       float64 `json:"disk_gb"`
	HourlyUSD    float64 `json:"hourly_usd"`
	RecoveryGBPM float64 `json:"recovery_gb_per_min"`
}

// Policy is the spec a user writes in the custom resource.
type Policy struct {
	MinNodes          int     `json:"min_nodes"`
	MaxNodes          int     `json:"max_nodes"`
	TargetP95Ms       float64 `json:"target_p95_ms"`
	UpCooldownMin     int     `json:"up_cooldown_min"`
	DownCooldownMin   int     `json:"down_cooldown_min"`
	StableMin         int     `json:"stable_min"`
	DiskWatermarkPct  float64 `json:"disk_watermark_pct"`
	ScaleDownBelowPct float64 `json:"scale_down_below_pct"`
}

const SaturatedMs = 2000

// Check rejects a policy the controller cannot run safely.
func Check(p Policy) error {
	switch {
	case p.MinNodes < 1 || p.MaxNodes > 40 || p.MinNodes > p.MaxNodes:
		return errors.New("nodes: need 1 <= min <= max <= 40")
	case p.TargetP95Ms < 60 || p.TargetP95Ms > 2000:
		return errors.New("target p95 must be between 60 and 2000 ms")
	case p.UpCooldownMin < 0 || p.DownCooldownMin < 0 || p.StableMin < 1 || p.UpCooldownMin > 30 || p.DownCooldownMin > 30 || p.StableMin > 30:
		return errors.New("cooldowns must be 0-30 minutes and the stable window 1-30")
	case p.DiskWatermarkPct < 50 || p.DiskWatermarkPct > 95:
		return errors.New("disk watermark must be 50-95%")
	case p.ScaleDownBelowPct < 10 || p.ScaleDownBelowPct > 90:
		return errors.New("scale-down threshold must be 10-90% of target")
	}
	return nil
}

// P95 is the latency model: queueing grows as 1/(1-utilisation) and saturates near full load.
func P95(n Node, qps float64, serving int) int {
	if serving <= 0 {
		return SaturatedMs
	}
	u := qps / (float64(serving) * n.CapacityQPS)
	if u >= 0.95 {
		return SaturatedMs
	}
	return int(math.Round(n.BaseP95Ms / (1 - u)))
}

func copies(ix Index) int { return ix.Primaries * (ix.Replicas + 1) }

func dataGB(ix Index) float64 { return float64(copies(ix)) * ix.ShardGB }

// Floor is the fewest nodes the cluster can run on, and the rule that sets it.
func Floor(ix Index, n Node, p Policy) (int, string) {
	disk := int(math.Ceil(dataGB(ix) / (n.DiskGB * p.DiskWatermarkPct / 100)))
	floor, why := p.MinNodes, fmt.Sprintf("policy minimum of %d nodes", p.MinNodes)
	if ix.Replicas+1 > floor {
		floor, why = ix.Replicas+1, fmt.Sprintf("%d copies of each shard need %d separate nodes", ix.Replicas+1, ix.Replicas+1)
	}
	if disk > floor {
		floor, why = disk, fmt.Sprintf("%.0f GB of shards fit under the %.0f%% disk watermark only on %d nodes", dataGB(ix), p.DiskWatermarkPct, disk)
	}
	return floor, why
}

// Needed is the node count that keeps p95 at or under target for this load, never below the floor.
func Needed(ix Index, n Node, p Policy, qps float64) int {
	perNode := n.CapacityQPS * (1 - n.BaseP95Ms/p.TargetP95Ms)
	need := int(math.Ceil(qps/perNode - 1e-9))
	f, _ := Floor(ix, n, p)
	return max(need, f)
}

// WarmupMin is how long a new node spends restoring its share of shards from the object-store snapshot.
func WarmupMin(ix Index, n Node, newTotal int) int {
	return max(1, int(math.Ceil(dataGB(ix)/float64(newTotal)/n.RecoveryGBPM)))
}

type Decision struct {
	Minute   int     `json:"minute"`
	QPS      float64 `json:"qps"`
	Serving  int     `json:"serving"`
	Warming  int     `json:"warming"`
	P95Ms    int     `json:"p95_ms"`
	Action   string  `json:"action"`
	Delta    int     `json:"delta"`
	Rule     string  `json:"rule"`
	Reason   string  `json:"reason"`
	MovedGB  float64 `json:"moved_gb"`
	NeededAt int     `json:"needed"`
}

type Summary struct {
	PeakNodes      int     `json:"peak_nodes"`
	MinutesOver    int     `json:"minutes_over_target"`
	WorstP95Ms     int     `json:"worst_p95_ms"`
	NodeMinutes    int     `json:"node_minutes"`
	CostUSD        float64 `json:"cost_usd"`
	StaticNodes    int     `json:"static_nodes"`
	StaticCostUSD  float64 `json:"static_cost_usd"`
	ScaleUps       int     `json:"scale_ups"`
	ScaleDowns     int     `json:"scale_downs"`
	Blocked        int     `json:"blocked"`
	FinalNodes     int     `json:"final_nodes"`
	FloorNodes     int     `json:"floor_nodes"`
	FloorReason    string  `json:"floor_reason"`
	TargetP95Ms    float64 `json:"target_p95_ms"`
	MovedGB        float64 `json:"moved_gb"`
	ScenarioName   string  `json:"scenario"`
	StartingNodes  int     `json:"starting_nodes"`
	DurationMin    int     `json:"duration_min"`
	SavedVsStatic  float64 `json:"saved_vs_static_usd"`
	ScaleUpLagMins int     `json:"first_scale_up_minute"`
	PeakNeeded     int     `json:"peak_needed"`
	OnTarget       bool    `json:"on_target"`
	Suggestion     string  `json:"suggestion"`
}

type Run struct {
	Decisions []Decision `json:"decisions"`
	Summary   Summary    `json:"summary"`
}

type warming struct{ ready, count int }

// Simulate runs the controller over a load trace, one decision per minute.
func Simulate(sc Scenario) Run {
	ix, n, p := sc.Index, sc.Node, sc.Policy
	floor, floorWhy := Floor(ix, n, p)
	serving := max(sc.StartNodes, floor)
	var pending []warming
	lastUp, lastDown := -1000, -1000
	calm := 0
	var out []Decision
	s := Summary{ScenarioName: sc.Name, FloorNodes: floor, FloorReason: floorWhy, TargetP95Ms: p.TargetP95Ms, StartingNodes: serving, DurationMin: len(sc.QPS), ScaleUpLagMins: -1}
	for m, qps := range sc.QPS {
		kept := pending[:0]
		for _, w := range pending {
			if w.ready <= m {
				serving += w.count
			} else {
				kept = append(kept, w)
			}
		}
		pending = kept
		warm := 0
		for _, w := range pending {
			warm += w.count
		}
		total := serving + warm
		p95 := P95(n, qps, serving)
		need := Needed(ix, n, p, qps)
		d := Decision{Minute: m, QPS: qps, Serving: serving, Warming: warm, P95Ms: p95, NeededAt: need, Action: "hold"}
		if float64(p95) < p.TargetP95Ms*p.ScaleDownBelowPct/100 {
			calm++
		} else {
			calm = 0
		}
		switch {
		case need > total && total >= p.MaxNodes:
			d.Action, d.Rule = "blocked", "max-nodes"
			d.Reason = fmt.Sprintf("p95 is %d ms against a %.0f ms target and %d nodes are needed, but the policy caps the cluster at %d nodes. Raise the cap, add hardware, or shed load.", p95, p.TargetP95Ms, need, p.MaxNodes)
		case need > total && m-lastUp < p.UpCooldownMin:
			d.Rule = "up-cooldown"
			d.Reason = fmt.Sprintf("%d nodes are needed and %d are serving or warming, but the last scale-up was %d min ago; cooldown is %d min.", need, total, m-lastUp, p.UpCooldownMin)
		case need > total:
			add := min(need, p.MaxNodes) - total
			wm := WarmupMin(ix, n, total+add)
			moved := math.Round(dataGB(ix)/float64(total+add)*float64(add)*10) / 10
			pending = append(pending, warming{ready: m + wm, count: add})
			lastUp, calm = m, 0
			d.Action, d.Delta, d.Rule, d.MovedGB = "scale-up", add, "latency-over-target", moved
			if need > p.MaxNodes {
				d.Rule = "latency-over-target-capped"
			}
			d.Reason = fmt.Sprintf("At %.0f queries per second the cluster needs %d nodes to keep p95 under %.0f ms (now %d ms on %d serving). Adding %d; they restore %.1f GB of shards from the snapshot and serve in %d min.", qps, min(need, p.MaxNodes), p.TargetP95Ms, p95, serving, add, moved, wm)
			if s.ScaleUpLagMins < 0 {
				s.ScaleUpLagMins = m
			}
		case warm > 0:
			d.Rule = "warming"
			d.Reason = fmt.Sprintf("%d nodes are still restoring shards; no other change until they serve.", warm)
		case serving > floor && calm >= p.StableMin && m-lastUp >= p.DownCooldownMin && m-lastDown >= p.DownCooldownMin:
			peak := qps
			for _, q := range sc.QPS[max(0, m-p.StableMin+1) : m+1] {
				peak = max(peak, q)
			}
			after := P95(n, peak, serving-1)
			if float64(after) <= p.TargetP95Ms*0.8 {
				moved := math.Round(dataGB(ix)/float64(serving)*10) / 10
				serving--
				lastDown, calm = m, 0
				d.Action, d.Delta, d.Rule, d.MovedGB = "scale-down", -1, "sustained-low-latency", moved
				d.Reason = fmt.Sprintf("p95 has stayed under %.0f%% of target for %d min. With one node fewer, the busiest recent minute (%.0f queries per second) would run at %d ms. Draining one node and relocating %.1f GB of shards first.", p.ScaleDownBelowPct, p.StableMin, peak, after, moved)
			} else {
				d.Rule = "headroom"
				d.Reason = fmt.Sprintf("Latency is low, but one node fewer would put p95 at %d ms at the recent peak, above 80%% of target.", after)
			}
		case serving <= floor && calm >= p.StableMin:
			d.Rule = "floor"
			d.Reason = fmt.Sprintf("Latency is low but %d nodes is the floor: %s.", floor, floorWhy)
		case float64(p95) > p.TargetP95Ms:
			d.Rule = "settling"
			d.Reason = fmt.Sprintf("p95 is %d ms, over target, and %d nodes are already serving; no further change.", p95, total)
		default:
			d.Rule = "in-band"
			d.Reason = fmt.Sprintf("p95 is %d ms against a %.0f ms target; no change.", p95, p.TargetP95Ms)
		}
		switch d.Action {
		case "scale-up":
			s.ScaleUps++
		case "scale-down":
			s.ScaleDowns++
		case "blocked":
			s.Blocked++
		}
		if float64(p95) > p.TargetP95Ms {
			s.MinutesOver++
		}
		s.WorstP95Ms = max(s.WorstP95Ms, p95)
		s.MovedGB += d.MovedGB
		billed := serving + warm + max(d.Delta, 0)
		s.NodeMinutes += billed
		s.PeakNodes = max(s.PeakNodes, billed)
		s.StaticNodes = max(s.StaticNodes, need)
		out = append(out, d)
	}
	s.FinalNodes = serving
	for _, w := range pending {
		s.FinalNodes += w.count
	}
	s.PeakNeeded = s.StaticNodes
	s.StaticNodes = min(s.StaticNodes, p.MaxNodes)
	s.OnTarget = s.MinutesOver == 0
	switch {
	case s.Blocked > 0:
		s.Suggestion = fmt.Sprintf("raise the node cap from %d to %d or add hardware, because the cap blocked scaling", p.MaxNodes, s.PeakNeeded)
	case s.MinutesOver > 0:
		s.Suggestion = "keep one warm spare node, because the minutes over target were new nodes restoring shards"
	case s.ScaleDowns > 0:
		s.Suggestion = "shorten the calm window to shrink sooner, because latency stayed on target with room to spare"
	default:
		s.Suggestion = "no change needed"
	}
	s.MovedGB = math.Round(s.MovedGB*10) / 10
	s.CostUSD = math.Round(float64(s.NodeMinutes)*n.HourlyUSD/60*100) / 100
	s.StaticCostUSD = math.Round(float64(s.StaticNodes*len(sc.QPS))*n.HourlyUSD/60*100) / 100
	s.SavedVsStatic = math.Round((s.StaticCostUSD-s.CostUSD)*100) / 100
	return Run{Decisions: out, Summary: s}
}
