package web

import (
	"fmt"
	"slices"
	"sort"
	"strings"

	"cutoffcheck/internal/code"
	"cutoffcheck/internal/netmodel"
)

// A visitor changes the network only by picking from these lists.

type Value struct {
	Value string `json:"value"`
	Text  string `json:"text"`
}

type Field struct {
	ID      string  `json:"id"`
	Text    string  `json:"text"`
	Current string  `json:"current"`
	Values  []Value `json:"values"`
}

type Target struct {
	ID     string  `json:"id"`
	Group  string  `json:"group"`
	Text   string  `json:"text"`
	Fields []Field `json:"fields"`
}

const removeField = "remove"

// extraRanges are address ranges offered beside those the code already names.
var extraRanges = []string{"0.0.0.0/0", "10.0.0.0/8", "10.20.0.0/16", "10.20.0.0/17", "10.20.0.0/19", "10.20.16.0/20", "10.20.10.0/24", "10.30.0.0/16"}

func ranges(topo netmodel.Topology, resources []code.Resource) []Value {
	seen := map[string]bool{}
	for _, r := range extraRanges {
		seen[r] = true
	}
	for _, r := range resources {
		if r.Kind != netmodel.KindRoute && r.Kind != netmodel.KindRule {
			continue
		}
		for _, a := range []string{"source", "destination"} {
			if v := r.Text(a); v != "" {
				seen[v] = true
			}
		}
	}
	names := map[string]string{"0.0.0.0/0": "everything"}
	for _, d := range topo.Devices {
		for _, n := range d.Networks {
			names[n.CIDR] = strings.ToLower(n.Name)
		}
	}
	for _, c := range topo.Connections {
		if _, ok := names[c.Destination]; !ok {
			names[c.Destination] = c.What
		}
	}
	var out []Value
	for v := range seen {
		text := v
		if n := names[v]; n != "" {
			text += " (" + n + ")"
		}
		out = append(out, Value{v, text})
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Value < out[j].Value })
	return out
}

// with makes sure the current value is one of the choices.
func with(values []Value, current string) []Value {
	if slices.ContainsFunc(values, func(v Value) bool { return v.Value == current }) {
		return values
	}
	return append([]Value{{current, current}}, values...)
}

func plainValues(list ...string) []Value {
	out := make([]Value, len(list))
	for i, v := range list {
		out[i] = Value{v, v}
	}
	return out
}

func title(s string) string { return strings.ToUpper(s[:1]) + s[1:] }

func describe(topo netmodel.Topology, r code.Resource) string {
	what := "route"
	if r.Kind == netmodel.KindRule {
		what = "firewall rule"
	}
	return fmt.Sprintf("%s '%s' on the %s", title(what), r.Name, strings.ToLower(topo.Name(r.Device)))
}

// Choices lists every route and firewall rule with what can be changed about it.
func Choices(topo netmodel.Topology, resources []code.Resource) []Target {
	addresses := ranges(topo, resources)
	var out []Target
	for _, r := range resources {
		if r.Kind != netmodel.KindRoute && r.Kind != netmodel.KindRule {
			continue
		}
		t := Target{ID: r.Label, Group: topo.Name(r.Device), Text: describe(topo, r)}
		add := func(id, text string, values []Value) {
			t.Fields = append(t.Fields, Field{id, text, r.Text(id), with(values, r.Text(id))})
		}
		if r.Kind == netmodel.KindRoute {
			d, _ := topo.Device(r.Device)
			var hops []Value
			for _, l := range d.Links {
				name := strings.ToLower(topo.Name(l))
				if l == netmodel.Internet {
					name = "the internet"
				}
				hops = append(hops, Value{l, name})
			}
			hops = append(hops, Value{netmodel.Discard, "nowhere (throw it away)"})
			add("destination", "For these addresses", addresses)
			add("next_hop", "Send traffic to", hops)
			add("metric", "Preference (lower wins)", plainValues("5", "10", "20", "100"))
		} else {
			add("action", "Allow or drop", []Value{{"permit", "permit (allow)"}, {"deny", "deny (drop)"}})
			add("position", "Place in the list", plainValues("5", "45", "105", "145", "175", "500"))
			add("source", "From", addresses)
			add("destination", "To", addresses)
			add("port", "Port", plainValues("any", "22", "53", "80", "443", "5432", "9100", "1000-9999"))
		}
		t.Fields = append(t.Fields, Field{removeField, "Remove it", "", []Value{{removeField, "remove it from the code"}}})
		out = append(out, t)
	}
	sort.SliceStable(out, func(i, j int) bool { return out[i].Group < out[j].Group })
	return out
}

// allowed says whether the three picks are all from the lists.
func allowed(targets []Target, target, field, value string) bool {
	for _, t := range targets {
		if t.ID != target {
			continue
		}
		for _, f := range t.Fields {
			if f.ID == field {
				return slices.ContainsFunc(f.Values, func(v Value) bool { return v.Value == value })
			}
		}
	}
	return false
}
