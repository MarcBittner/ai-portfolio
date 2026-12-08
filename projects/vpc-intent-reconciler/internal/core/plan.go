package core

import (
	"sort"
	"strings"
)

type Action struct {
	Op      string      `json:"op"`
	Key     string      `json:"key"`
	Detail  string      `json:"detail"`
	Blocked bool        `json:"blocked"`
	Reasons []Violation `json:"reasons,omitempty"`
}

type Plan struct {
	Actions    []Action    `json:"actions"`
	Violations []Violation `json:"violations"`
}

func (p Plan) Pending() (apply, blocked int) {
	for _, a := range p.Actions {
		if a.Blocked {
			blocked++
		} else {
			apply++
		}
	}
	return
}

func describe(r Res) string {
	keys := make([]string, 0, len(r.Attrs))
	for k := range r.Attrs {
		keys = append(keys, k)
	}
	sort.Strings(keys)
	parts := make([]string, 0, len(keys))
	for _, k := range keys {
		parts = append(parts, k+"="+r.Attrs[k])
	}
	return strings.Join(parts, " ")
}

// Diff turns the gap between intent and the fabric into ordered actions. Creates and updates of a
// resource that breaks an invariant are blocked; deletes of unmanaged resources never are.
func Diff(desired, observed State) Plan {
	viol := Check(desired)
	byKey := map[string][]Violation{}
	for _, v := range viol {
		byKey[v.Key] = append(byKey[v.Key], v)
	}
	var creates, deletes []Action
	for _, r := range desired.List() {
		o, has := observed[r.Key()]
		switch {
		case !has:
			creates = append(creates, Action{"create", r.Key(), describe(r), len(byKey[r.Key()]) > 0, byKey[r.Key()]})
		case !o.equal(r):
			creates = append(creates, Action{"update", r.Key(), changed(o, r), len(byKey[r.Key()]) > 0, byKey[r.Key()]})
		}
	}
	list := observed.List()
	for i := len(list) - 1; i >= 0; i-- {
		if _, want := desired[list[i].Key()]; !want {
			deletes = append(deletes, Action{"delete", list[i].Key(), describe(list[i]), false, nil})
		}
	}
	return Plan{append(deletes, creates...), viol}
}

func changed(from, to Res) string {
	var out []string
	keys := map[string]bool{}
	for k := range from.Attrs {
		keys[k] = true
	}
	for k := range to.Attrs {
		keys[k] = true
	}
	sorted := make([]string, 0, len(keys))
	for k := range keys {
		sorted = append(sorted, k)
	}
	sort.Strings(sorted)
	for _, k := range sorted {
		if from.Attrs[k] != to.Attrs[k] {
			out = append(out, k+": "+from.Attrs[k]+" -> "+to.Attrs[k])
		}
	}
	return strings.Join(out, "; ")
}

// Apply executes the unblocked actions against a copy of the fabric.
func Apply(desired, observed State, p Plan) (State, int) {
	next := observed.Clone()
	n := 0
	for _, a := range p.Actions {
		if a.Blocked {
			continue
		}
		if a.Op == "delete" {
			delete(next, a.Key)
		} else {
			next.Put(desired.Clone()[a.Key])
		}
		n++
	}
	return next, n
}

// Reach reports which VPC pairs can talk: same tenant needs a peering, cross tenant needs both
// approvals. Peering is not transitive.
func Reach(s State) map[string]bool {
	out := map[string]bool{}
	for _, p := range s.ofKind("peering") {
		a, b := s["vpc/"+p.Attrs["a"]], s["vpc/"+p.Attrs["b"]]
		if a.ID == "" || b.ID == "" {
			continue
		}
		ok := true
		if a.Attrs["tenant"] != b.Attrs["tenant"] {
			ap := strings.Join(splitList(p.Attrs["approved"]), ",")
			ok = strings.Contains(","+ap+",", ","+a.Attrs["tenant"]+",") && strings.Contains(","+ap+",", ","+b.Attrs["tenant"]+",")
		}
		if ok {
			out[a.ID+"|"+b.ID] = true
			out[b.ID+"|"+a.ID] = true
		}
	}
	return out
}
