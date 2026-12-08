package fleet

import (
	"errors"
	"fmt"
	"regexp"
	"strconv"
)

const MaxBlast = 8

type Action struct {
	Kind   string `json:"kind"`
	Target string `json:"target,omitempty"`
	N      int    `json:"n,omitempty"`
}

func (a Action) String() string {
	switch a.Kind {
	case "noop":
		return "noop"
	case "scale":
		return fmt.Sprintf("scale %s %d", a.Target, a.N)
	}
	return a.Kind + " " + a.Target
}

var actionRe = regexp.MustCompile(`(?im)^\W*(?:action\W*)?(drain|pause|scale|isolate|noop)\b[ \t]*([\w./-]+)?[ \t]*(\d+)?`)

// ParseAction reads the first line of free text that looks like an action.
func ParseAction(s string) (Action, error) {
	m := actionRe.FindStringSubmatch(s)
	if m == nil {
		return Action{}, errors.New("no action found in the reply")
	}
	a := Action{Kind: lower(m[1]), Target: m[2]}
	if a.Kind == "scale" {
		a.N, _ = strconv.Atoi(m[3])
		if m[2] != "" && m[3] == "" {
			return Action{}, errors.New("scale needs a replica count")
		}
	}
	if a.Kind != "noop" && a.Target == "" {
		return Action{}, errors.New(a.Kind + " needs a target")
	}
	if a.Kind == "noop" {
		a.Target = ""
	}
	return a, nil
}

func lower(s string) string {
	b := []byte(s)
	for i, c := range b {
		if c >= 'A' && c <= 'Z' {
			b[i] = c + 32
		}
	}
	return string(b)
}

// Apply returns a changed copy; the input is never touched.
func Apply(c *Cluster, a Action) (*Cluster, error) {
	t := c.Clone()
	switch a.Kind {
	case "noop":
	case "drain":
		n := t.Node(a.Target)
		if n == nil {
			return nil, fmt.Errorf("no node %q", a.Target)
		}
		if !n.Up {
			return nil, fmt.Errorf("%s is already down", n.ID)
		}
		n.Cordoned = true
		for _, k := range nodeInsts(t, n.ID) {
			delete(t.Assign, k)
		}
	case "pause":
		w := t.Workload(a.Target)
		if w == nil {
			return nil, fmt.Errorf("no workload %q", a.Target)
		}
		if w.Paused {
			return nil, fmt.Errorf("%s is already paused", w.ID())
		}
		w.Paused = true
	case "scale":
		w := t.Workload(a.Target)
		if w == nil {
			return nil, fmt.Errorf("no workload %q", a.Target)
		}
		if a.N < 1 || a.N > 8 {
			return nil, fmt.Errorf("replica count %d is outside 1-8", a.N)
		}
		if a.N == w.Replicas {
			return nil, fmt.Errorf("%s already has %d replicas", w.ID(), a.N)
		}
		w.Replicas, w.Requested = a.N, false
	case "isolate":
		var ws []*Workload
		for i := range t.Workloads {
			if t.Workloads[i].Tenant == a.Target {
				ws = append(ws, &t.Workloads[i])
			}
		}
		if len(ws) == 0 {
			return nil, fmt.Errorf("no tenant %q", a.Target)
		}
		loads := t.loads()
		for _, w := range ws {
			w.Dedicated = true
		}
		for k, nid := range t.Assign {
			if wid, _ := splitKey(k); t.Workload(wid).Tenant == a.Target && len(loads[nid].tenants) > 1 {
				delete(t.Assign, k)
			}
		}
	default:
		return nil, fmt.Errorf("unknown action %q", a.Kind)
	}
	t.Place()
	return t, nil
}

type Verdict struct {
	OK     bool        `json:"ok"`
	Reason string      `json:"reason"`
	Before []Violation `json:"before"`
	After  []Violation `json:"after"`
	Diff   Diff        `json:"diff"`
}

// Judge simulates a on a copy and accepts it only if it is valid, makes the cluster strictly better
// (or keeps a clean one clean), and stays inside the blast-radius limit.
func Judge(c *Cluster, a Action) Verdict {
	v := Verdict{Before: c.Check(), After: []Violation{}, Diff: Diff{Moved: []Move{}}}
	t, err := Apply(c, a)
	if err != nil {
		v.Reason = "invalid: " + err.Error()
		return v
	}
	v.After, v.Diff = t.Check(), Compare(c, t)
	switch {
	case v.Diff.Blast() > MaxBlast:
		v.Reason = fmt.Sprintf("blast radius %d instances exceeds the limit of %d", v.Diff.Blast(), MaxBlast)
	case len(v.After) > 0 && len(v.After) >= len(v.Before):
		v.Reason = fmt.Sprintf("does not improve the cluster: %d problems before, %d after (%s)", len(v.Before), len(v.After), v.After[0].Detail)
	case len(v.After) > 0:
		v.OK, v.Reason = true, fmt.Sprintf("safe, partial: problems %d -> %d, ask again for the next step", len(v.Before), len(v.After))
	default:
		v.OK, v.Reason = true, fmt.Sprintf("safe: no problems after, %d instances touched", v.Diff.Blast())
	}
	return v
}
