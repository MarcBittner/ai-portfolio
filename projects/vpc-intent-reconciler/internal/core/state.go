package core

import (
	"sort"
	"strings"
)

// Res is one resource. Kind is vpc, subnet, rule, peering or bgp; all properties are strings so
// the diff, the patch language and the UI treat every kind the same way.
type Res struct {
	Kind  string            `json:"kind"`
	ID    string            `json:"id"`
	Attrs map[string]string `json:"attrs"`
}

func (r Res) Key() string { return r.Kind + "/" + r.ID }

type State map[string]Res

func (s State) Clone() State {
	c := State{}
	for k, r := range s {
		a := make(map[string]string, len(r.Attrs))
		for ak, av := range r.Attrs {
			a[ak] = av
		}
		c[k] = Res{r.Kind, r.ID, a}
	}
	return c
}

func (s State) Put(r Res) { s[r.Key()] = r }

func (s State) List() []Res {
	out := make([]Res, 0, len(s))
	for _, r := range s {
		out = append(out, r)
	}
	sort.Slice(out, func(i, j int) bool {
		return kindRank(out[i].Kind) < kindRank(out[j].Kind) || (kindRank(out[i].Kind) == kindRank(out[j].Kind) && out[i].ID < out[j].ID)
	})
	return out
}

func FromList(l []Res) State {
	s := State{}
	for _, r := range l {
		if r.Attrs == nil {
			r.Attrs = map[string]string{}
		}
		s.Put(r)
	}
	return s
}

func kindRank(k string) int {
	switch k {
	case "vpc":
		return 0
	case "subnet":
		return 1
	case "peering":
		return 2
	case "rule":
		return 3
	case "bgp":
		return 4
	}
	return 9
}

func (s State) ofKind(k string) []Res {
	var out []Res
	for _, r := range s.List() {
		if r.Kind == k {
			out = append(out, r)
		}
	}
	return out
}

func (r Res) equal(o Res) bool {
	if len(r.Attrs) != len(o.Attrs) {
		return false
	}
	for k, v := range r.Attrs {
		if o.Attrs[k] != v {
			return false
		}
	}
	return true
}

func splitList(s string) []string {
	var out []string
	for _, p := range strings.Split(s, ",") {
		if p = strings.TrimSpace(p); p != "" {
			out = append(out, p)
		}
	}
	return out
}
