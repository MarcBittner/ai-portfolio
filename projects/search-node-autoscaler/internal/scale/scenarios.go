package scale

import (
	"fmt"
	"strings"
)

type Scenario struct {
	ID         string    `json:"id"`
	Name       string    `json:"name"`
	Story      string    `json:"story"`
	Index      Index     `json:"index"`
	Node       Node      `json:"node"`
	Policy     Policy    `json:"policy"`
	StartNodes int       `json:"start_nodes"`
	QPS        []float64 `json:"qps"`
}

func DefaultIndex() Index { return Index{Name: "products", Primaries: 6, Replicas: 1, ShardGB: 30} }

func DefaultNode() Node {
	return Node{CapacityQPS: 400, BaseP95Ms: 40, DiskGB: 200, HourlyUSD: 0.68, RecoveryGBPM: 24}
}

func DefaultPolicy() Policy {
	return Policy{MinNodes: 2, MaxNodes: 12, TargetP95Ms: 150, UpCooldownMin: 2, DownCooldownMin: 5, StableMin: 5, DiskWatermarkPct: 85, ScaleDownBelowPct: 50}
}

func trace(minutes int, f func(m int) float64) []float64 {
	q := make([]float64, minutes)
	for m := range q {
		q[m] = f(m)
	}
	return q
}

func Scenarios() []Scenario {
	base := func(id, name, story string, start int, q []float64) Scenario {
		return Scenario{ID: id, Name: name, Story: story, Index: DefaultIndex(), Node: DefaultNode(), Policy: DefaultPolicy(), StartNodes: start, QPS: q}
	}
	ramp := base("morning-ramp", "Morning ramp", "Query load climbs from 300 to 2400 per second over 40 minutes, then holds.", 3,
		trace(60, func(m int) float64 { return 300 + 2100*float64(min(m, 40))/40 }))
	spike := base("flash-spike", "Flash spike", "Steady 600 queries per second, then 2400 for eight minutes from minute 20 (a sale goes live), then back.", 3,
		trace(60, func(m int) float64 {
			if m >= 20 && m < 28 {
				return 2400
			}
			return 600
		}))
	lull := base("night-lull", "Night lull", "The evening peak of 2000 queries per second fades to 200 over 30 minutes. How far can the cluster shrink?", 8,
		trace(60, func(m int) float64 { return 2000 - 1800*float64(min(m, 30))/30 }))
	site := base("disconnected-site", "Disconnected site", "A self-hosted cluster in an air-gapped site has 4 nodes of fixed hardware. Load climbs to 3000 queries per second.", 3,
		trace(40, func(m int) float64 { return 400 + 2600*float64(min(m, 25))/25 }))
	site.Policy.MaxNodes = 4
	return []Scenario{ramp, spike, lull, site}
}

func Find(id string) (Scenario, bool) {
	for _, s := range Scenarios() {
		if s.ID == id {
			return s, true
		}
	}
	return Scenario{}, false
}

// Resource renders the policy as the custom resource an operator would reconcile.
func Resource(sc Scenario) string {
	p, ix := sc.Policy, sc.Index
	return strings.TrimSpace(fmt.Sprintf(`
apiVersion: search.demo/v1alpha1
kind: SearchCluster
metadata:
  name: %s
spec:
  dataNodes:
    min: %d
    max: %d
    storageGi: %.0f
  indices:
    - name: %s
      primaries: %d
      replicas: %d
  autoscaling:
    targetP95Ms: %.0f
    scaleUpCooldownMinutes: %d
    scaleDownCooldownMinutes: %d
    scaleDownWhenBelowPercent: %.0f
    stableWindowMinutes: %d
    diskWatermarkPercent: %.0f
  recovery:
    source: object-store-snapshot
`, sc.ID, p.MinNodes, p.MaxNodes, sc.Node.DiskGB, ix.Name, ix.Primaries, ix.Replicas, p.TargetP95Ms, p.UpCooldownMin, p.DownCooldownMin, p.ScaleDownBelowPct, p.StableMin, p.DiskWatermarkPct))
}

// Facts is the only text the model sees when asked to explain one decision.
func Facts(sc Scenario, d Decision) string {
	return fmt.Sprintf("Minute %d of the %s scenario. Load %.0f queries per second. Serving nodes %d, warming nodes %d. Observed p95 %d ms; target %.0f ms. Nodes needed for this load %d. Action: %s (%+d nodes). Rule: %s. Controller reason: %s",
		d.Minute, strings.ToLower(sc.Name), d.QPS, d.Serving, d.Warming, d.P95Ms, sc.Policy.TargetP95Ms, d.NeededAt, d.Action, d.Delta, d.Rule, d.Reason)
}
