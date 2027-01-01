package engine

import (
	"fmt"
	"sort"
	"strings"

	"cutoffcheck/internal/netmodel"
)

type ConnResult struct {
	Sentence string `json:"sentence"`
	Short    string `json:"short"`
	Before   bool   `json:"before"`
	After    bool   `json:"after"`
	Packet   Packet `json:"-"`
	Trace    Trace  `json:"-"`
}

// Flow is traffic between two named places.
type Flow struct {
	From  string `json:"from"`
	To    string `json:"to"`
	What  string `json:"what"`
	Count int    `json:"count"`
}

type Violation struct {
	ID       string `json:"id"`
	Standard string `json:"standard"`
	Example  string `json:"example"`
	Packet   Packet `json:"-"`
}

type Report struct {
	Pieces      int          `json:"pieces"`
	Connections []ConnResult `json:"connections"`
	Lost        []Flow       `json:"lost"`
	Opened      []Flow       `json:"opened"`
	LostPieces  int          `json:"lost_pieces"`
	OpenPieces  int          `json:"open_pieces"`
	Broken      []Violation  `json:"broken"`
	Stopped     bool         `json:"stopped"`
	// NewlyOpen is one packet that arrives now and did not before.
	NewlyOpen *Packet `json:"-"`
}

// Standard is a rule the network must keep whatever the change.
type Standard struct {
	ID, Text string
	Broken   func(topo netmodel.Topology, p Packet, t Trace) bool
}

var Standards = []Standard{
	{"inbound", "Nothing from the internet may open a connection to the offices or the data center.",
		func(_ netmodel.Topology, p Packet, t Trace) bool {
			return t.Arrived && !isPrivate(p.Src) && isPrivate(p.Dst)
		}},
	{"database", "Only the order system servers may reach the database.",
		func(topo netmodel.Topology, p Packet, t Trace) bool {
			db, _, _ := prefix(topo.Database)
			user, _, _ := prefix(topo.DatabaseUser)
			return t.Arrived && db.has(p.Dst) && !user.has(p.Src) && !sameNetwork(topo, p)
		}},
	{"private", "Nothing may leave for the internet with a private address.",
		func(_ netmodel.Topology, _ Packet, t Trace) bool { return t.Leaked }},
	{"loop", "No traffic may be sent round in a circle.",
		func(_ netmodel.Topology, _ Packet, t Trace) bool { return t.Loop() }},
}

func sameNetwork(topo netmodel.Topology, p Packet) bool {
	for _, d := range topo.Devices {
		for _, w := range d.Networks {
			if r, _, err := prefix(w.CIDR); err == nil && r.has(p.Src) && r.has(p.Dst) {
				return true
			}
		}
	}
	return false
}

// ServiceName names one protocol and port in words.
func ServiceName(proto string, port int) string {
	switch proto {
	case "tcp", "udp":
		return fmt.Sprintf("%s port %d", strings.ToUpper(proto), port)
	case "icmp":
		return "ping"
	}
	return "another protocol"
}

// place names a range of addresses the way a person would.
func (s *Pieces) place(v uint32, source bool) string {
	if db, _, err := prefix(s.after.topo.Database); err == nil && db.has(v) {
		return "the database"
	}
	for _, d := range s.after.devices {
		for _, w := range d.networks {
			if w.has(v) {
				return strings.ToLower(w.name)
			}
		}
		for _, m := range d.members {
			if m.vip == v {
				return "the order system address " + m.VIP
			}
		}
	}
	for _, c := range s.after.topo.Connections {
		if r, _, err := prefix(c.Destination); err == nil && r.lo == r.hi && r.lo == v {
			return c.What
		}
	}
	if !isPrivate(v) {
		if source {
			return "the internet"
		}
		return "addresses on the internet"
	}
	return "unused private addresses"
}

type flows struct {
	order []string
	by    map[string]*flowSet
}

type flowSet struct {
	from, to string
	services map[service]bool
	count    int
}

func (f *flows) add(from, to string, sv service) {
	k := from + "\x00" + to
	if f.by == nil {
		f.by = map[string]*flowSet{}
	}
	x := f.by[k]
	if x == nil {
		x = &flowSet{from: from, to: to, services: map[service]bool{}}
		f.by[k] = x
		f.order = append(f.order, k)
	}
	x.services[sv] = true
	x.count++
}

// describe turns the services of a flow into words: "TCP port 443", "all traffic".
func describe(set map[service]bool, all []service) string {
	var parts []string
	everything := true
	for _, proto := range []string{"tcp", "udp", "icmp", "other"} {
		var ranges [][2]int
		total := 0
		for _, sv := range all {
			if sv.proto != proto {
				continue
			}
			total++
			if !set[sv] {
				everything = false
				continue
			}
			if n := len(ranges); n > 0 && ranges[n-1][1]+1 == sv.lo {
				ranges[n-1][1] = sv.hi
			} else {
				ranges = append(ranges, [2]int{sv.lo, sv.hi})
			}
		}
		if len(ranges) == 0 {
			continue
		}
		label := map[string]string{"tcp": "TCP", "udp": "UDP", "icmp": "ping", "other": "other protocols"}[proto]
		if proto == "icmp" || proto == "other" {
			parts = append(parts, label)
			continue
		}
		if len(ranges) == 1 && ranges[0] == [2]int{0, 65535} {
			parts = append(parts, label+" all ports")
			continue
		}
		var ps []string
		for _, r := range ranges {
			if r[0] == r[1] {
				ps = append(ps, fmt.Sprint(r[0]))
			} else {
				ps = append(ps, fmt.Sprintf("%d to %d", r[0], r[1]))
			}
		}
		if len(ps) > 3 {
			ps = append(ps[:3], "more")
		}
		word := " port "
		if len(ranges) > 1 || ranges[0][0] != ranges[0][1] {
			word = " ports "
		}
		parts = append(parts, label+word+strings.Join(ps, ", "))
	}
	if everything {
		return "all traffic"
	}
	return strings.Join(parts, "; ")
}

func (f *flows) list(all []service) []Flow {
	var out []Flow
	for _, k := range f.order {
		x := f.by[k]
		out = append(out, Flow{x.from, x.to, describe(x.services, all), x.count})
	}
	// Named places first.
	rank := func(x Flow) int {
		n := 0
		for _, s := range []string{x.From, x.To} {
			if strings.HasPrefix(s, "unused") || strings.HasPrefix(s, "addresses on") {
				n++
			}
		}
		return n
	}
	sort.SliceStable(out, func(i, j int) bool { return rank(out[i]) < rank(out[j]) })
	return out
}

// host picks a readable address inside a range.
func host(r span) uint32 {
	if r.hi-r.lo >= 25 {
		return r.lo + 25
	}
	return r.lo
}

// Compare walks every piece of all traffic through both networks.
func Compare(topo netmodel.Topology, before, after netmodel.Config) (Report, error) {
	var rep Report
	s, err := Space(topo, before, after)
	if err != nil {
		return rep, err
	}
	type conn struct {
		src, dst span
		failed   bool
		seen     bool
	}
	conns := make([]conn, len(topo.Connections))
	for i, c := range topo.Connections {
		src, _, err1 := prefix(c.Source)
		dst, _, err2 := prefix(c.Destination)
		if err1 != nil || err2 != nil {
			return rep, fmt.Errorf("connection %s: bad address", c.What)
		}
		conns[i] = conn{src: src, dst: dst}
		verb := "lose"
		if c.Verb == "reaches" {
			verb = "loses"
		}
		rep.Connections = append(rep.Connections, ConnResult{
			Sentence: c.Who + " " + c.Verb + " " + c.What,
			Short:    strings.ToLower(c.Who[:1]) + c.Who[1:] + " " + verb + " " + c.What,
			Before:   true, After: true,
		})
	}
	var lost, opened flows
	broken := map[string]Violation{}
	rank := map[string]int{}
	openRank := 0
	s.each(func(src, dst span, sv service, p Packet) {
		rep.Pieces++
		b, a := s.before.walk(p, false), s.after.walk(p, false)
		if b.Connected && !a.Connected {
			rep.LostPieces++
			lost.add(s.place(p.Src, true), s.place(p.Dst, false), sv)
		}
		if a.Arrived && !b.Arrived {
			rep.OpenPieces++
			if x, n := example(src, dst, sv, usualPorts); isPrivate(p.Dst) && n > openRank {
				rep.NewlyOpen, openRank = &x, n
			}
			opened.add(s.place(p.Src, true), s.place(p.Dst, false), sv)
		}
		for _, st := range Standards {
			ports := usualPorts
			if db, _, err := prefix(topo.Database); err == nil && db.has(dst.lo) {
				ports = append([]int{5432}, usualPorts...)
			}
			x, n := example(src, dst, sv, ports)
			if n > rank[st.ID] && st.Broken(topo, p, a) && !st.Broken(topo, p, b) {
				words := fmt.Sprintf("%s (%s) to %s (%s), %s", s.place(x.Src, true), text(x.Src), s.place(x.Dst, false), text(x.Dst), ServiceName(x.Proto, int(x.Port)))
				broken[st.ID], rank[st.ID] = Violation{st.ID, st.Text, words, x}, n
			}
		}
		for i, c := range topo.Connections {
			x := &conns[i]
			if sv.proto != c.Protocol || c.Port < sv.lo || c.Port > sv.hi || src.lo < x.src.lo || src.hi > x.src.hi || dst.lo < x.dst.lo || dst.hi > x.dst.hi {
				continue
			}
			r := &rep.Connections[i]
			r.Before = r.Before && b.Connected
			r.After = r.After && a.Connected
			// The packet shown is a failing one if there is any.
			if !x.seen || (!a.Connected && !x.failed) {
				x.seen, x.failed = true, !a.Connected
				r.Packet = Packet{host(src), host(dst), c.Protocol, uint16(c.Port)}
			}
		}
	})
	for i := range rep.Connections {
		rep.Connections[i].Trace = s.after.Walk(rep.Connections[i].Packet)
	}
	rep.Lost, rep.Opened = lost.list(s.services), opened.list(s.services)
	for _, st := range Standards {
		if v, ok := broken[st.ID]; ok {
			rep.Broken = append(rep.Broken, v)
		}
	}
	rep.Stopped = len(rep.Broken) > 0
	for _, c := range rep.Connections {
		if c.Before && !c.After {
			rep.Stopped = true
		}
	}
	return rep, nil
}

// documented are the address ranges kept for examples, so a sample from the internet reads as one.
var documented = []string{"198.51.100.25/32", "203.0.113.10/32", "192.0.2.25/32"}

var usualPorts = []int{443, 22, 80, 53}

// example picks the packet of a piece that a person would recognize, and says how recognizable
// it is. Every packet of a piece is treated alike, so any of them is a true example.
func example(src, dst span, sv service, ports []int) (Packet, int) {
	p := Packet{Src: host(src), Dst: host(dst), Proto: sv.proto, Port: uint16(sv.lo)}
	score := 1
	if !isPrivate(p.Src) {
		for _, d := range documented {
			if r, _, err := prefix(d); err == nil && src.lo <= r.lo && r.lo <= src.hi {
				p.Src, score = r.lo, score+4
				break
			}
		}
	}
	switch sv.proto {
	case "tcp":
		score += 2
	case "udp":
		score++
	default:
		return p, score
	}
	for i, port := range ports {
		if sv.lo <= port && port <= sv.hi {
			p.Port = uint16(port)
			return p, score*10 + len(ports) - i
		}
	}
	if p.Port == 0 {
		p.Port = uint16(max(sv.lo, 1))
	}
	return p, score * 10
}

// Source and Destination are the packet's addresses as text.
func (p Packet) Source() string      { return text(p.Src) }
func (p Packet) Destination() string { return text(p.Dst) }
