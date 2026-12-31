// Package netplan allocates address blocks, finds overlaps and traces a packet path.
package netplan

import (
	"fmt"
	"net/netip"
	"strings"
)

// Network is one cloud network: its node range and, for a cluster, its pod range.
type Network struct {
	Name  string         `json:"name"`
	Cloud string         `json:"cloud"`
	Nodes netip.Prefix   `json:"nodes"`
	Pods  netip.Prefix   `json:"pods"`
	Peers []string       `json:"peers"`
}

const maxNetworks = 200

// ParseFleet reads one network per line: name cloud node-cidr [pod-cidr|-] [peer,peer].
func ParseFleet(text string) ([]Network, error) {
	var out []Network
	seen := map[string]bool{}
	for i, line := range strings.Split(text, "\n") {
		f := strings.Fields(line)
		if len(f) == 0 || strings.HasPrefix(f[0], "#") {
			continue
		}
		bad := func(field, why string) error { return fmt.Errorf("networks line %d, %s: %s", i+1, field, why) }
		if len(f) < 3 || len(f) > 5 {
			return nil, bad("columns", "write: name cloud node-cidr [pod-cidr or -] [peer,peer]")
		}
		n := Network{Name: f[0], Cloud: f[1], Peers: []string{}}
		if seen[n.Name] {
			return nil, bad("name", n.Name+" is used twice")
		}
		seen[n.Name] = true
		if _, ok := Clouds[n.Cloud]; !ok {
			return nil, bad("cloud", "use aws, azure or gcp")
		}
		var err error
		if n.Nodes, err = prefix(f[2]); err != nil {
			return nil, bad("node-cidr", err.Error())
		}
		if len(f) > 3 && f[3] != "-" {
			if n.Pods, err = prefix(f[3]); err != nil {
				return nil, bad("pod-cidr", err.Error())
			}
		}
		if len(f) > 4 {
			n.Peers = strings.Split(f[4], ",")
		}
		out = append(out, n)
		if len(out) > maxNetworks {
			return nil, fmt.Errorf("networks: at most %d lines", maxNetworks)
		}
	}
	return out, nil
}

func prefix(s string) (netip.Prefix, error) {
	p, err := netip.ParsePrefix(s)
	if err != nil || !p.Addr().Is4() {
		return netip.Prefix{}, fmt.Errorf("%q is not an IPv4 block like 10.1.0.0/20", s)
	}
	if p != p.Masked() {
		return netip.Prefix{}, fmt.Errorf("%s has host bits set; did you mean %s", s, p.Masked())
	}
	return p, nil
}

// Overlap is a pair of ranges that share addresses.
type Overlap struct {
	A      string `json:"a"`
	ARange string `json:"a_range"`
	B      string `json:"b"`
	BRange string `json:"b_range"`
	Peered bool   `json:"peered"`
	Effect string `json:"effect"`
}

// Overlaps compares every range with every other; peered pairs are live faults.
func Overlaps(fleet []Network) []Overlap {
	type r struct {
		n    int
		kind string
		p    netip.Prefix
	}
	var rs []r
	for i, n := range fleet {
		rs = append(rs, r{i, "nodes", n.Nodes})
		if n.Pods.IsValid() {
			rs = append(rs, r{i, "pods", n.Pods})
		}
	}
	out := []Overlap{}
	for i := range rs {
		for _, b := range rs[i+1:] {
			a := rs[i]
			if !a.p.Overlaps(b.p) {
				continue
			}
			x, y := fleet[a.n], fleet[b.n]
			o := Overlap{A: x.Name, ARange: a.kind + " " + a.p.String(), B: y.Name, BRange: b.kind + " " + b.p.String(), Peered: a.n != b.n && peered(x, y)}
			switch {
			case a.n == b.n:
				o.Effect = "the node and pod ranges of one network collide"
			case o.Peered:
				o.Effect = "already peered: one side cannot reach these addresses on the other"
			default:
				o.Effect = "cannot be peered or joined by VPN until one side is renumbered"
			}
			out = append(out, o)
		}
	}
	return out
}

func peered(a, b Network) bool {
	for _, p := range a.Peers {
		if p == b.Name {
			return true
		}
	}
	for _, p := range b.Peers {
		if p == a.Name {
			return true
		}
	}
	return false
}
