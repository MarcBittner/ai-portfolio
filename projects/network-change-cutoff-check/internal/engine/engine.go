// Package engine follows traffic through a network and compares two networks.
//
// A request is matched on each firewall in order, first match wins, against the addresses it
// left with: the source is translated only on the way out. A route is chosen by the longest
// prefix, then the lower metric. A firewall lets an answer back only if it saw the request.
package engine

import (
	"fmt"
	"net/netip"
	"slices"
	"sort"
	"strconv"
	"strings"

	"cutoffcheck/internal/netmodel"
)

type Packet struct {
	Src, Dst uint32
	Proto    string
	Port     uint16
}

type Hop struct {
	Way    string `json:"way"`
	Device string `json:"device"`
	Name   string `json:"name"`
	Note   string `json:"note"`
	OK     bool   `json:"ok"`
}

type Fail struct {
	Way    string `json:"way"`
	Device string `json:"device"`
	Kind   string `json:"kind"`
	Rule   string `json:"rule,omitempty"`
}

type Trace struct {
	Arrived   bool
	Connected bool
	// Leaked: the request left for the internet with a private address.
	Leaked bool
	Hops   []Hop
	Fail   *Fail
}

func (t Trace) Loop() bool { return t.Fail != nil && t.Fail.Kind == "loop" }

// span is a range of addresses, both ends included.
type span struct{ lo, hi uint32 }

func (s span) has(v uint32) bool { return v >= s.lo && v <= s.hi }

func prefix(s string) (span, int, error) {
	p, err := netip.ParsePrefix(s)
	if err != nil || !p.Addr().Is4() {
		return span{}, 0, fmt.Errorf("not an IPv4 range: %q", s)
	}
	a := p.Masked().Addr().As4()
	lo := uint32(a[0])<<24 | uint32(a[1])<<16 | uint32(a[2])<<8 | uint32(a[3])
	return span{lo, lo | uint32(1<<(32-p.Bits())-1)}, p.Bits(), nil
}

func address(s string) (uint32, error) {
	r, _, err := prefix(s + "/32")
	return r.lo, err
}

func text(v uint32) string {
	return netip.AddrFrom4([4]byte{byte(v >> 24), byte(v >> 16), byte(v >> 8), byte(v)}).String()
}

var private = []span{{0x0a000000, 0x0affffff}, {0xac100000, 0xac1fffff}, {0xc0a80000, 0xc0a8ffff}}

func isPrivate(v uint32) bool {
	return private[0].has(v) || private[1].has(v) || private[2].has(v)
}

type route struct {
	netmodel.Route
	dst  span
	bits int
}

type rule struct {
	netmodel.Rule
	src, dst span
	lo, hi   int
}

type attached struct {
	span
	bits int
	name string
}

type member struct {
	netmodel.Member
	vip uint32
}

type nat struct {
	netmodel.NAT
	src span
	to  uint32
}

type device struct {
	netmodel.Device
	routes   []route
	rules    []rule
	networks []attached
	members  []member
	nats     []nat
}

type Net struct {
	topo    netmodel.Topology
	devices []*device
	byID    map[string]int
}

// ports reads "any", "443" or "1000-2000".
func ports(s string) (int, int, error) {
	if s == "any" {
		return 0, 65535, nil
	}
	a, b, ok := strings.Cut(s, "-")
	if !ok {
		b = a
	}
	lo, err1 := strconv.Atoi(a)
	hi, err2 := strconv.Atoi(b)
	if err1 != nil || err2 != nil || lo < 0 || hi > 65535 || lo > hi {
		return 0, 0, fmt.Errorf("not a port or port range: %q", s)
	}
	return lo, hi, nil
}

func Build(topo netmodel.Topology, cfg netmodel.Config) (*Net, error) {
	n := &Net{topo: topo, byID: map[string]int{}}
	for i, d := range topo.Devices {
		dev := &device{Device: d}
		for _, w := range d.Networks {
			s, bits, err := prefix(w.CIDR)
			if err != nil {
				return nil, err
			}
			dev.networks = append(dev.networks, attached{s, bits, w.Name})
		}
		n.devices = append(n.devices, dev)
		n.byID[d.ID] = i
	}
	find := func(id string) (*device, error) {
		i, ok := n.byID[id]
		if !ok {
			return nil, fmt.Errorf("no device %q", id)
		}
		return n.devices[i], nil
	}
	for _, r := range cfg.Routes {
		d, err := find(r.Device)
		if err != nil {
			return nil, err
		}
		s, bits, err := prefix(r.Destination)
		if err != nil {
			return nil, err
		}
		d.routes = append(d.routes, route{r, s, bits})
	}
	for _, r := range cfg.Rules {
		d, err := find(r.Device)
		if err != nil {
			return nil, err
		}
		src, _, err1 := prefix(r.Source)
		dst, _, err2 := prefix(r.Destination)
		lo, hi, err3 := ports(r.Port)
		for _, err := range []error{err1, err2, err3} {
			if err != nil {
				return nil, err
			}
		}
		d.rules = append(d.rules, rule{r, src, dst, lo, hi})
	}
	for _, x := range cfg.NATs {
		d, err := find(x.Device)
		if err != nil {
			return nil, err
		}
		s, _, err1 := prefix(x.Source)
		to, err2 := address(x.Translated)
		if err1 != nil || err2 != nil {
			return nil, fmt.Errorf("translation %s: bad address", x.Name)
		}
		d.nats = append(d.nats, nat{x, s, to})
	}
	for _, m := range cfg.Members {
		d, err := find(m.Device)
		if err != nil {
			return nil, err
		}
		vip, err := address(m.VIP)
		if err != nil {
			return nil, err
		}
		d.members = append(d.members, member{m, vip})
	}
	for _, d := range n.devices {
		sort.Slice(d.routes, func(i, j int) bool {
			a, b := d.routes[i], d.routes[j]
			if a.bits != b.bits {
				return a.bits > b.bits
			}
			if a.Metric != b.Metric {
				return a.Metric < b.Metric
			}
			return a.Name < b.Name
		})
		sort.Slice(d.rules, func(i, j int) bool {
			a, b := d.rules[i], d.rules[j]
			if a.Position != b.Position {
				return a.Position < b.Position
			}
			return a.Name < b.Name
		})
	}
	return n, nil
}

// origin is the device a source address sits behind; outside is the internet.
func (n *Net) origin(src uint32) (at int, outside, ok bool) {
	for i, d := range n.devices {
		for _, w := range d.networks {
			if w.has(src) {
				return i, false, true
			}
		}
	}
	if isPrivate(src) {
		return 0, false, false
	}
	i, ok := n.byID["edge"]
	return i, true, ok
}

func (d *device) connected(v uint32) (attached, bool) {
	for _, w := range d.networks {
		if w.has(v) {
			return w, true
		}
	}
	return attached{}, false
}

// next picks where d sends v: "" when it is delivered here.
func (d *device) next(v uint32) (here bool, r *route) {
	for i := range d.routes {
		if d.routes[i].dst.has(v) {
			r = &d.routes[i]
			break
		}
	}
	if w, ok := d.connected(v); ok && (r == nil || w.bits >= r.bits) {
		return true, nil
	}
	return false, r
}

func (d *device) match(p Packet) *rule {
	for i := range d.rules {
		r := &d.rules[i]
		if !r.src.has(p.Src) || !r.dst.has(p.Dst) || (r.Protocol != "any" && r.Protocol != p.Proto) {
			continue
		}
		if r.Port != "any" && ((p.Proto != "tcp" && p.Proto != "udp") || int(p.Port) < r.lo || int(p.Port) > r.hi) {
			continue
		}
		return r
	}
	return nil
}

type walker struct {
	n      *Net
	record bool
	t      Trace
}

func (w *walker) hop(way string, d *device, ok bool, format string, args ...any) {
	if w.record {
		w.t.Hops = append(w.t.Hops, Hop{way, d.ID, d.Name, fmt.Sprintf(format, args...), ok})
	}
}

func (w *walker) fail(way string, d *device, kind, by, format string, args ...any) {
	w.t.Fail = &Fail{way, d.ID, kind, by}
	w.hop(way, d, false, format, args...)
}

// Walk follows a request and, if it arrives, its answer.
func (n *Net) Walk(p Packet) Trace { return n.walk(p, true) }

func (n *Net) walk(p Packet, record bool) Trace {
	w := walker{n: n, record: record}
	at, outside, ok := n.origin(p.Src)
	if !ok {
		return w.t
	}
	if !outside {
		if a, ok := n.devices[at].connected(p.Src); ok && a.has(p.Dst) {
			w.t.Arrived, w.t.Connected = true, true
			return w.t
		}
	}
	var seen, saw uint64
	translated := uint32(0)
	natted, toInternet := false, false
	for {
		d := n.devices[at]
		if seen&(1<<at) != 0 {
			w.fail("request", d, "loop", "", "has seen this request before: it goes round in a circle")
			return w.t
		}
		seen |= 1 << at
		passed := ""
		if d.Firewall {
			r := d.match(p)
			if r == nil {
				w.fail("request", d, "rule", "", "drops it: no firewall rule lets it through")
				return w.t
			}
			if r.Action != "permit" {
				w.fail("request", d, "rule", r.Name, "drops it: firewall rule '%s' denies it", r.Name)
				return w.t
			}
			saw |= 1 << at
			if record {
				passed = fmt.Sprintf("firewall rule '%s' allows it; ", r.Name)
			}
		}
		if outside && d.ID == "edge" {
			for _, x := range d.nats {
				if x.to == p.Dst {
					w.fail("request", d, "translation", "", "has no translation for a connection started outside")
					return w.t
				}
			}
		}
		vip, healthy, servers := false, false, 0
		for _, m := range d.members {
			if m.vip != p.Dst {
				continue
			}
			vip = true
			if m.Enabled && (p.Proto == "icmp" || (p.Proto == "tcp" && int(p.Port) == m.Port)) {
				healthy = true
				servers++
			}
		}
		if vip {
			if !healthy {
				w.fail("request", d, "nomember", "", "has no server in service for this address and port")
				return w.t
			}
			w.hop("request", d, true, "%shands it to one of %d servers in service", passed, servers)
			break
		}
		here, r := d.next(p.Dst)
		if here {
			a, _ := d.connected(p.Dst)
			w.hop("request", d, true, "%sdelivers it to %s", passed, strings.ToLower(a.name))
			break
		}
		if r == nil {
			w.fail("request", d, "noroute", "", "%shas no route for %s", passed, text(p.Dst))
			return w.t
		}
		if r.NextHop == netmodel.Discard {
			w.fail("request", d, "discard", r.Name, "%sthrows it away: route '%s' (%s) discards", passed, r.Name, r.Destination)
			return w.t
		}
		if !slices.Contains(d.Links, r.NextHop) {
			w.fail("request", d, "noroute", r.Name, "%sroute '%s' points at a device it is not wired to", passed, r.Name)
			return w.t
		}
		if r.NextHop == netmodel.Internet {
			if isPrivate(p.Dst) {
				w.fail("request", d, "discard", r.Name, "%ssends a private address to the internet, which drops it", passed)
				return w.t
			}
			for _, x := range d.nats {
				if x.Out == r.NextHop && x.src.has(p.Src) {
					translated, natted = x.to, true
				}
			}
			if natted {
				w.hop("request", d, true, "%sreplaces the sender %s with %s and sends it to the internet", passed, text(p.Src), text(translated))
			} else if isPrivate(p.Src) {
				w.t.Arrived, w.t.Leaked = true, true
				w.hop("request", d, true, "%ssends it to the internet with its private address", passed)
				w.fail("answer", d, "private", "", "never gets it back: the internet cannot send to %s", text(p.Src))
				return w.t
			} else {
				w.hop("request", d, true, "%ssends it to the internet", passed)
			}
			toInternet = true
			break
		}
		if record {
			w.hop("request", d, true, "%ssends it to the %s (route '%s', %s)", passed, strings.ToLower(n.topo.Name(r.NextHop)), r.Name, r.Destination)
		}
		next, ok := n.byID[r.NextHop]
		if !ok {
			w.fail("request", d, "noroute", r.Name, "route '%s' points at no device", r.Name)
			return w.t
		}
		at = next
	}
	w.t.Arrived = true

	back := p.Src
	if natted {
		back = translated
	}
	if toInternet {
		at = n.byID["edge"]
	}
	seen = 0
	for {
		d := n.devices[at]
		if seen&(1<<at) != 0 {
			w.fail("answer", d, "loop", "", "has seen this answer before: it goes round in a circle")
			return w.t
		}
		seen |= 1 << at
		passed := ""
		if d.Firewall {
			if saw&(1<<at) == 0 {
				w.fail("answer", d, "state", "", "drops the answer: this firewall never saw the request")
				return w.t
			}
			if record {
				passed = "knows this connection; "
			}
		}
		if natted && back == translated && d.ID == "edge" {
			back = p.Src
			if record {
				passed += fmt.Sprintf("puts %s back; ", text(p.Src))
			}
		}
		here, r := d.next(back)
		if here {
			w.hop("answer", d, true, "%sdelivers the answer", passed)
			w.t.Connected = true
			return w.t
		}
		if r == nil {
			w.fail("answer", d, "noroute", "", "%shas no route back to %s", passed, text(back))
			return w.t
		}
		if r.NextHop == netmodel.Discard {
			w.fail("answer", d, "discard", r.Name, "%sthrows the answer away: route '%s' (%s) discards", passed, r.Name, r.Destination)
			return w.t
		}
		if !slices.Contains(d.Links, r.NextHop) {
			w.fail("answer", d, "noroute", r.Name, "%sroute '%s' points at a device it is not wired to", passed, r.Name)
			return w.t
		}
		if r.NextHop == netmodel.Internet {
			if outside && !isPrivate(back) {
				w.hop("answer", d, true, "%ssends the answer out to the internet", passed)
				w.t.Connected = true
				return w.t
			}
			w.fail("answer", d, "private", r.Name, "%ssends the answer to the internet, which cannot reach %s", passed, text(back))
			return w.t
		}
		if record {
			w.hop("answer", d, true, "%ssends the answer to the %s (route '%s', %s)", passed, strings.ToLower(n.topo.Name(r.NextHop)), r.Name, r.Destination)
		}
		next, ok := n.byID[r.NextHop]
		if !ok {
			w.fail("answer", d, "noroute", r.Name, "route '%s' points at no device", r.Name)
			return w.t
		}
		at = next
	}
}
