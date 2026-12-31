package netplan

import (
	"fmt"
	"net/netip"
	"sort"
	"strconv"
	"strings"
)

var overhead = map[string]int{"none": 0, "gre": 24, "vxlan": 50, "ipsec": 73}

var hops = map[string]bool{"peering": true, "vpn": true, "appliance": true, "local": true, "internet": true, "drop": true}

type route struct {
	side string
	to   netip.Prefix
	hop  string
}

type rule struct {
	side, dir, action, proto, port string
	priority                       int
	from                           netip.Prefix
}

type path struct {
	src, dst    netip.Addr
	proto, port string
	size, mtu   int
	encap       []string
	routes      []route
	rules       []rule
}

// Step is one decision on the way; OK false means the packet stops here.
type Step struct {
	Name string `json:"name"`
	OK   bool   `json:"ok"`
	Note string `json:"note"`
}

// Result is the trace of one packet and its reply.
type Result struct {
	Delivered bool   `json:"delivered"`
	Verdict   string `json:"verdict"`
	Fix       string `json:"fix"`
	Steps     []Step `json:"steps"`
}

const maxLines = 200

func parsePath(text string) (path, error) {
	p := path{size: 1400, mtu: 1500}
	lines := strings.Split(text, "\n")
	if len(lines) > maxLines {
		return p, fmt.Errorf("path: at most %d lines", maxLines)
	}
	for i, line := range lines {
		f := strings.Fields(line)
		if len(f) == 0 || strings.HasPrefix(f[0], "#") {
			continue
		}
		bad := func(why string) error { return fmt.Errorf("path line %d: %s", i+1, why) }
		var err error
		switch f[0] {
		case "packet":
			if len(f) != 6 {
				return p, bad("write: packet SOURCE-IP DEST-IP tcp|udp PORT BYTES")
			}
			if p.src, err = netip.ParseAddr(f[1]); err != nil || !p.src.Is4() {
				return p, bad("source is not an IPv4 address")
			}
			if p.dst, err = netip.ParseAddr(f[2]); err != nil || !p.dst.Is4() {
				return p, bad("destination is not an IPv4 address")
			}
			p.proto, p.port = f[3], f[4]
			if p.proto != "tcp" && p.proto != "udp" {
				return p, bad("protocol is tcp or udp")
			}
			if n, e := strconv.Atoi(p.port); e != nil || n < 1 || n > 65535 {
				return p, bad("port is 1 to 65535")
			}
			if p.size, err = strconv.Atoi(f[5]); err != nil || p.size < 40 || p.size > 9000 {
				return p, bad("bytes is 40 to 9000")
			}
		case "link":
			if len(f) < 2 {
				return p, bad("write: link MTU [gre|vxlan|ipsec ...]")
			}
			if p.mtu, err = strconv.Atoi(f[1]); err != nil || p.mtu < 576 || p.mtu > 9216 {
				return p, bad("MTU is 576 to 9216")
			}
			p.encap = f[2:]
			for _, e := range p.encap {
				if _, ok := overhead[e]; !ok {
					return p, bad("encapsulation is gre, vxlan or ipsec")
				}
			}
		case "route":
			if len(f) != 4 || (f[1] != "source" && f[1] != "dest") || !hops[f[3]] {
				return p, bad("write: route source|dest CIDR peering|vpn|appliance|local|internet|drop")
			}
			to, err := prefix(f[2])
			if err != nil {
				return p, bad(err.Error())
			}
			p.routes = append(p.routes, route{f[1], to, f[3]})
		case "rule":
			const use = "write: rule source|dest out|in PRIORITY allow|deny tcp|udp|any PORT|any CIDR"
			if len(f) != 8 || (f[1] != "source" && f[1] != "dest") || (f[2] != "out" && f[2] != "in") || (f[4] != "allow" && f[4] != "deny") {
				return p, bad(use)
			}
			pr, e1 := strconv.Atoi(f[3])
			from, e2 := prefix(f[7])
			if e1 != nil || e2 != nil {
				return p, bad(use)
			}
			p.rules = append(p.rules, rule{side: f[1], dir: f[2], priority: pr, action: f[4], proto: f[5], port: f[6], from: from})
		default:
			return p, bad("a line starts with packet, link, route or rule")
		}
	}
	if !p.src.IsValid() {
		return p, fmt.Errorf("path: a packet line is needed")
	}
	sort.SliceStable(p.rules, func(i, j int) bool { return p.rules[i].priority < p.rules[j].priority })
	return p, nil
}

func (p path) lookup(side string, to netip.Addr) (route, bool) {
	best, found := route{}, false
	for _, r := range p.routes {
		if r.side == side && r.to.Contains(to) && (!found || r.to.Bits() > best.to.Bits()) {
			best, found = r, true
		}
	}
	return best, found
}

func (p path) filter(side, dir string, peer netip.Addr) (bool, string) {
	for _, r := range p.rules {
		if r.side == side && r.dir == dir && (r.proto == "any" || r.proto == p.proto) && (r.port == "any" || r.port == p.port) && r.from.Contains(peer) {
			return r.action == "allow", fmt.Sprintf("priority %d %s %s %s %s decides", r.priority, r.action, r.proto, r.port, r.from)
		}
	}
	return false, "no rule matches, and the default here is deny"
}

// Trace walks the packet out and the reply back and stops at the first fault.
func Trace(text string) (Result, error) {
	p, err := parsePath(text)
	if err != nil {
		return Result{}, err
	}
	res := Result{Steps: []Step{}}
	add := func(name string, ok bool, note, fix string) bool {
		res.Steps = append(res.Steps, Step{name, ok, note})
		if !ok {
			res.Verdict, res.Fix = "Stops at: "+name, fix
		}
		return ok
	}
	ok, note := p.filter("source", "out", p.dst)
	if !add("outbound rule at the source", ok, note, fmt.Sprintf("Allow %s %s out to %s with a priority lower than the rule that decided.", p.proto, p.port, p.dst)) {
		return res, nil
	}
	forward := func(side string, to netip.Addr, name string) (route, bool) {
		r, found := p.lookup(side, to)
		switch {
		case !found:
			return r, add(name, false, fmt.Sprintf("no route contains %s", to), fmt.Sprintf("Add a route on the %s side that contains %s.", side, to))
		case r.hop == "drop" || r.hop == "internet":
			return r, add(name, false, fmt.Sprintf("longest match is %s, next hop %s", r.to, r.hop), fmt.Sprintf("Add a more specific route for %s through the peering or VPN, or remove %s.", to, r.to))
		}
		return r, add(name, true, fmt.Sprintf("longest match is %s, next hop %s", r.to, r.hop), "")
	}
	out, ok := forward("source", p.dst, "route to the destination")
	if !ok {
		return res, nil
	}
	total, parts := p.size, []string{fmt.Sprintf("%d byte packet", p.size)}
	for _, e := range p.encap {
		total += overhead[e]
		parts = append(parts, fmt.Sprintf("%d %s", overhead[e], e))
	}
	note = fmt.Sprintf("%s = %d bytes on a link with MTU %d", strings.Join(parts, " + "), total, p.mtu)
	room := p.mtu - (total - p.size)
	if !add("size on the link", total <= p.mtu, note, fmt.Sprintf("Lower the MTU inside the tunnel to %d, or clamp TCP MSS to %d. Small pings pass, large transfers hang.", room, room-40)) {
		return res, nil
	}
	ok, note = p.filter("dest", "in", p.src)
	if !add("inbound rule at the destination", ok, note, fmt.Sprintf("Allow %s %s in from %s with a priority lower than the rule that decided.", p.proto, p.port, p.src)) {
		return res, nil
	}
	back, ok := forward("dest", p.src, "route for the reply")
	if !ok {
		return res, nil
	}
	sym := (out.hop == "appliance") == (back.hop == "appliance")
	if !add("same way back", sym, fmt.Sprintf("out through %s, back through %s", out.hop, back.hop), "A stateful firewall that sees only one direction drops the connection. Send both directions through the appliance, or neither.") {
		return res, nil
	}
	res.Delivered, res.Verdict = true, "Delivered, and the reply comes back"
	return res, nil
}
