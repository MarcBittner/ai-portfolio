package fleet

import (
	"fmt"
	"sort"
	"strings"
)

// Rules is the deterministic planner: the offline fallback, the eval baseline and the reference
// the model's proposal is compared against.
func Rules(c *Cluster) Action {
	viol := c.Check()
	if len(viol) == 0 {
		return Action{Kind: "noop"}
	}
	for _, v := range viol {
		if v.Kind == "isolation" {
			return Action{Kind: "isolate", Target: v.Tenant}
		}
	}
	for _, v := range viol {
		if v.Kind == "on-cordoned-node" {
			return Action{Kind: "drain", Target: v.Subject}
		}
	}
	var unplaced []Violation
	for _, v := range viol {
		if v.Kind == "unplaced" {
			unplaced = append(unplaced, v)
		}
	}
	if len(unplaced) == 0 {
		return Action{Kind: "noop"}
	}
	for _, v := range unplaced {
		wid, _ := splitKey(v.Subject)
		if w := c.Workload(wid); w.Requested {
			for n := w.Replicas - 1; n >= 1; n-- {
				if a := (Action{Kind: "scale", Target: wid, N: n}); Judge(c, a).OK && len(Judge(c, a).After) == 0 {
					return a
				}
			}
		}
	}
	ws := append([]Workload(nil), c.Workloads...)
	sort.SliceStable(ws, func(a, b int) bool { return ws[a].Priority > ws[b].Priority })
	best, bestN := Action{Kind: "noop"}, len(viol)
	for _, w := range ws {
		if w.Paused {
			continue
		}
		a := Action{Kind: "pause", Target: w.ID()}
		t, err := Apply(c, a)
		if err != nil {
			continue
		}
		if n := len(t.Check()); n < bestN {
			best, bestN = a, n
		}
		if bestN == 0 {
			break
		}
	}
	return best
}

// Summary is the only cluster text the model sees.
func Summary(c *Cluster, log []string) string {
	var b strings.Builder
	b.WriteString("Incident log:\n")
	for _, l := range log {
		b.WriteString("- " + l + "\n")
	}
	var downN, cord []string
	for _, n := range c.Nodes {
		if !n.Up {
			downN = append(downN, n.ID)
		} else if n.Cordoned {
			cord = append(cord, n.ID)
		}
	}
	fmt.Fprintf(&b, "Down nodes: %s. Cordoned nodes: %s.\nProblems:\n", orNone(downN), orNone(cord))
	viol := c.Check()
	for i, v := range viol {
		if i == 6 {
			fmt.Fprintf(&b, "- ... and %d more\n", len(viol)-6)
			break
		}
		b.WriteString("- " + v.Kind + ": " + v.Detail + "\n")
	}
	if len(viol) == 0 {
		b.WriteString("- none\n")
	}
	b.WriteString("Workloads (priority 1 critical, 3 batch):\n")
	for _, w := range c.Workloads {
		fl := ""
		if w.Paused {
			fl = " paused"
		}
		fmt.Fprintf(&b, "- %s p%d x%d%s\n", w.ID(), w.Priority, w.Replicas, fl)
	}
	return b.String()
}

func orNone(s []string) string {
	if len(s) == 0 {
		return "none"
	}
	return strings.Join(s, ",")
}

const SystemPrompt = "You operate a cluster of tenant MCP server instances. Reply with exactly one line, no explanation: ACTION: drain <node> | pause <tenant/workload> | scale <tenant/workload> <replicas> | isolate <tenant> | noop. Use ids exactly as written. Prefer noop when there are no problems. When capacity is short, pause the lowest-priority workload (highest priority number)."
