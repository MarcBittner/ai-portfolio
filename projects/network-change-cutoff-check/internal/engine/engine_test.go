package engine_test

import (
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math/rand/v2"
	"net/netip"
	"os"
	"slices"
	"strings"
	"testing"

	"cutoffcheck/internal/code"
	"cutoffcheck/internal/engine"
	"cutoffcheck/internal/netmodel"
)

func base(t *testing.T) (netmodel.Topology, netmodel.Config) {
	t.Helper()
	var topo netmodel.Topology
	raw, err := os.ReadFile("../../network/topology.json")
	if err != nil {
		t.Fatal(err)
	}
	if err := json.Unmarshal(raw, &topo); err != nil {
		t.Fatal(err)
	}
	res, err := code.Load("../../network")
	if err != nil {
		t.Fatal(err)
	}
	cfg, err := code.Config(res)
	if err != nil {
		t.Fatal(err)
	}
	return topo, cfg
}

func clone(c netmodel.Config) netmodel.Config {
	return netmodel.Config{Routes: slices.Clone(c.Routes), Rules: slices.Clone(c.Rules),
		NATs: slices.Clone(c.NATs), Members: slices.Clone(c.Members)}
}

func route(t *testing.T, c *netmodel.Config, device, name string) *netmodel.Route {
	t.Helper()
	for i := range c.Routes {
		if c.Routes[i].Device == device && c.Routes[i].Name == name {
			return &c.Routes[i]
		}
	}
	t.Fatalf("no route %s %s", device, name)
	return nil
}

func rule(t *testing.T, c *netmodel.Config, device, name string) *netmodel.Rule {
	t.Helper()
	for i := range c.Rules {
		if c.Rules[i].Device == device && c.Rules[i].Name == name {
			return &c.Rules[i]
		}
	}
	t.Fatalf("no rule %s %s", device, name)
	return nil
}

func compare(t *testing.T, change func(c *netmodel.Config)) engine.Report {
	t.Helper()
	topo, before := base(t)
	after := clone(before)
	change(&after)
	r, err := engine.Compare(topo, before, after)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

func lost(r engine.Report) []string {
	var out []string
	for _, c := range r.Connections {
		if c.Before && !c.After {
			out = append(out, c.Short)
		}
	}
	return out
}

func broken(r engine.Report) []string {
	var out []string
	for _, v := range r.Broken {
		out = append(out, v.ID)
	}
	return out
}

func failOf(t *testing.T, r engine.Report, what string) *engine.Fail {
	t.Helper()
	for _, c := range r.Connections {
		if strings.Contains(c.Short, what) && !c.After && c.Trace.Fail != nil {
			return c.Trace.Fail
		}
	}
	t.Fatalf("no failing connection about %q in %v", what, lost(r))
	return nil
}

func TestTheNetworkAsWrittenCarriesEveryConnection(t *testing.T) {
	r := compare(t, func(*netmodel.Config) {})
	if len(r.Connections) != 8 {
		t.Fatalf("connections %d", len(r.Connections))
	}
	for _, c := range r.Connections {
		if !c.Before || !c.After {
			t.Errorf("%s does not work: %+v", c.Sentence, c.Trace.Fail)
		}
	}
	if r.Stopped || r.LostPieces != 0 || r.OpenPieces != 0 || r.Pieces < 1000 {
		t.Fatalf("stopped %v lost %d open %d pieces %d", r.Stopped, r.LostPieces, r.OpenPieces, r.Pieces)
	}
}

func tidy(dst string) func(c *netmodel.Config) {
	return func(c *netmodel.Config) {
		for i := range c.Routes {
			if c.Routes[i].Device == "core" && c.Routes[i].Name == "warehouse" {
				c.Routes[i].Destination = dst
			}
		}
	}
}

func TestTheTidierRouteCutsOffTheScannersOnTheWayBack(t *testing.T) {
	r := compare(t, tidy("10.20.16.0/20"))
	want := []string{"warehouse scanners lose the order system", "warehouse scanners lose the name server"}
	if !r.Stopped || !slices.Equal(lost(r), want) {
		t.Fatalf("lost %v", lost(r))
	}
	f := failOf(t, r, "order system")
	if f.Way != "answer" || f.Device != "edge" || f.Kind != "state" {
		t.Fatalf("fail %+v", f)
	}
	for _, c := range r.Connections[:1] {
		if !c.Trace.Arrived || c.Trace.Connected {
			t.Fatalf("the request arrives and the answer is lost: %+v", c.Trace)
		}
	}
}

func TestTheSafeVersionOfTheSameChangePasses(t *testing.T) {
	r := compare(t, tidy("10.20.0.0/16"))
	if r.Stopped || r.LostPieces != 0 || r.OpenPieces != 0 {
		t.Fatalf("stopped %v lost %v opened %v broken %v", r.Stopped, r.Lost, r.Opened, r.Broken)
	}
}

func TestTheLastLoadBalancerMemberCounts(t *testing.T) {
	one := compare(t, func(c *netmodel.Config) { c.Members[0].Enabled = false })
	if one.Stopped {
		t.Fatalf("one member left is enough: %v", lost(one))
	}
	none := compare(t, func(c *netmodel.Config) { c.Members[0].Enabled, c.Members[1].Enabled = false, false })
	if !none.Stopped || len(lost(none)) != 2 || failOf(t, none, "order system").Kind != "nomember" {
		t.Fatalf("lost %v", lost(none))
	}
}

func TestWithoutTheTranslationNoAnswerComesBackFromTheInternet(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) { c.NATs = nil })
	f := failOf(t, r, "internet")
	if f.Way != "answer" || f.Kind != "private" {
		t.Fatalf("fail %+v", f)
	}
	if !slices.Contains(broken(r), "private") {
		t.Fatalf("broken %v", broken(r))
	}
}

func TestALoopAndADeadEndAreDifferentAnswers(t *testing.T) {
	dead := compare(t, func(c *netmodel.Config) { route(t, c, "fw", "order-servers").NextHop = "discard" })
	loop := compare(t, func(c *netmodel.Config) { route(t, c, "fw", "service-addresses").NextHop = "core" })
	if f := failOf(t, loop, "order system"); f.Kind != "loop" {
		t.Fatalf("loop: %+v", f)
	}
	var kinds []string
	for _, c := range dead.Connections {
		if !c.After {
			kinds = append(kinds, c.Trace.Fail.Kind)
		}
	}
	if slices.Contains(kinds, "loop") {
		t.Fatalf("dead end reported as loop: %v", kinds)
	}
}

func TestLongestPrefixThenLowerMetric(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) {
		c.Routes = append(c.Routes, netmodel.Route{Device: "core", Name: "worse", Destination: "10.20.0.0/19", NextHop: "discard", Metric: 20})
	})
	if r.Stopped || r.LostPieces != 0 {
		t.Fatalf("a worse metric must not win: %v", lost(r))
	}
	r = compare(t, func(c *netmodel.Config) {
		c.Routes = append(c.Routes, netmodel.Route{Device: "core", Name: "narrow", Destination: "10.20.10.0/24", NextHop: "discard", Metric: 200})
	})
	if !r.Stopped {
		t.Fatal("a longer prefix must win over a better metric")
	}
}

func TestFirstMatchingRuleWins(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) { rule(t, c, "fw", "deny-the-rest").Position = 5 })
	if !r.Stopped || failOf(t, r, "database").Rule != "deny-the-rest" {
		t.Fatalf("lost %v", lost(r))
	}
}

func TestStandardNothingFromTheInternetReachesUs(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) { rule(t, c, "edge", "deny-the-rest").Action = "permit" })
	if !r.Stopped || !slices.Contains(broken(r), "inbound") || r.OpenPieces == 0 || len(lost(r)) != 0 {
		t.Fatalf("broken %v opened %v", broken(r), r.Opened)
	}
}

func TestStandardOnlyTheOrderSystemReachesTheDatabase(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) {
		c.Rules = append(c.Rules, netmodel.Rule{Device: "fw", Name: "quick-fix", Position: 5, Action: "permit",
			Source: "10.10.10.0/24", Destination: "10.30.20.5/32", Protocol: "tcp", Port: "5432"})
	})
	if !r.Stopped || !slices.Equal(broken(r), []string{"database"}) || r.OpenPieces == 0 {
		t.Fatalf("broken %v", broken(r))
	}
}

func TestTheExampleShownReadsLikeRealTraffic(t *testing.T) {
	for _, c := range []struct {
		device, port, database string
	}{{"fw", ":5432,", "nobody-else-database"}, {"edge", ":443,", "deny-the-rest"}} {
		r := compare(t, func(n *netmodel.Config) { rule(t, n, c.device, c.database).Action = "permit" })
		if len(r.Broken) == 0 {
			t.Fatalf("%s: nothing broken", c.database)
		}
		words := r.Broken[0].Example
		if strings.Contains(words, "port 0") || strings.Contains(words, "(0.") ||
			!strings.HasSuffix(words, "port "+strings.Trim(c.port, ":,")) {
			t.Errorf("%s: %s", c.database, words)
		}
	}
}

func TestStandardNoPrivateAddressLeaves(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) { c.NATs[0].Source = "10.30.0.0/16" })
	if !slices.Contains(broken(r), "private") {
		t.Fatalf("broken %v", broken(r))
	}
}

func TestStandardNoLoop(t *testing.T) {
	r := compare(t, func(c *netmodel.Config) {
		route(t, c, "wh", "unused-warehouse-space").Destination = "10.99.0.0/16"
		tidy("10.20.0.0/16")(c)
	})
	if !r.Stopped || !slices.Equal(broken(r), []string{"loop"}) || len(lost(r)) != 0 {
		t.Fatalf("broken %v lost %v", broken(r), lost(r))
	}
}

// The plain walk below shares no code with the engine: one packet, one linear search at a time.

type plain struct {
	topo netmodel.Topology
	cfg  netmodel.Config
}

func addr(v uint32) netip.Addr {
	var b [4]byte
	binary.BigEndian.PutUint32(b[:], v)
	return netip.AddrFrom4(b)
}

func in(cidr string, v uint32) bool { return netip.MustParsePrefix(cidr).Contains(addr(v)) }

func isPrivate(v uint32) bool { return addr(v).IsPrivate() }

func (p plain) attached(dev string, v uint32) int {
	d, _ := p.topo.Device(dev)
	for _, n := range d.Networks {
		if in(n.CIDR, v) {
			return netip.MustParsePrefix(n.CIDR).Bits()
		}
	}
	return -1
}

func (p plain) nextHop(dev string, dst uint32) (string, int, bool) {
	best := netmodel.Route{}
	bits, found := -1, false
	for _, r := range p.cfg.Routes {
		if r.Device != dev || !in(r.Destination, dst) {
			continue
		}
		b := netip.MustParsePrefix(r.Destination).Bits()
		if !found || b > bits || (b == bits && (r.Metric < best.Metric || (r.Metric == best.Metric && r.Name < best.Name))) {
			best, bits, found = r, b, true
		}
	}
	return best.NextHop, bits, found
}

func (p plain) permits(dev string, src, dst uint32, proto string, port uint16) bool {
	best := (*netmodel.Rule)(nil)
	for i := range p.cfg.Rules {
		r := &p.cfg.Rules[i]
		if r.Device != dev || !in(r.Source, src) || !in(r.Destination, dst) {
			continue
		}
		if r.Protocol != "any" && r.Protocol != proto {
			continue
		}
		if r.Port != "any" {
			lo, hi, ok := strings.Cut(r.Port, "-")
			if !ok {
				hi = lo
			}
			var l, h int
			json.Unmarshal([]byte(lo), &l)
			json.Unmarshal([]byte(hi), &h)
			if (proto != "tcp" && proto != "udp") || int(port) < l || int(port) > h {
				continue
			}
		}
		if best == nil || r.Position < best.Position || (r.Position == best.Position && r.Name < best.Name) {
			best = r
		}
	}
	return best != nil && best.Action == "permit"
}

func (p plain) linked(a, b string) bool {
	d, _ := p.topo.Device(a)
	return slices.Contains(d.Links, b)
}

// walk returns whether the request arrives, whether the answer gets back, and whether a loop was met.
func (p plain) walk(src, dst uint32, proto string, port uint16) (arrived, connected, loop bool) {
	at, outside := "", false
	for _, d := range p.topo.Devices {
		if p.attached(d.ID, src) >= 0 {
			at = d.ID
		}
	}
	if at == "" {
		at, outside = "edge", true
	}
	if p.attached(at, dst) >= 0 && !outside && p.attached(at, src) == p.attached(at, dst) && src>>8 == dst>>8 {
		return true, true, false
	}
	seen := map[string]bool{}
	state := map[string]bool{}
	natted := uint32(0)
	source := src
	for {
		if seen[at] {
			return false, false, true
		}
		seen[at] = true
		d, _ := p.topo.Device(at)
		if d.Firewall {
			if !p.permits(at, source, dst, proto, port) {
				return false, false, false
			}
			state[at] = true
		}
		if outside && at == "edge" {
			for _, n := range p.cfg.NATs {
				if n.Device == at && in(n.Translated+"/32", dst) {
					return false, false, false
				}
			}
		}
		vip, member := false, false
		for _, m := range p.cfg.Members {
			if m.Device == at && in(m.VIP+"/32", dst) {
				vip = true
				if m.Enabled && (proto == "icmp" || proto == "tcp" && int(port) == m.Port) {
					member = true
				}
			}
		}
		if vip {
			if !member {
				return false, false, false
			}
			break
		}
		next, bits, ok := p.nextHop(at, dst)
		if a := p.attached(at, dst); a >= 0 && (!ok || a >= bits) {
			break
		}
		if !ok || next == "discard" {
			return false, false, false
		}
		if !p.linked(at, next) {
			return false, false, false
		}
		if next == "internet" {
			if isPrivate(dst) {
				return false, false, false
			}
			for _, n := range p.cfg.NATs {
				if n.Device == at && n.Out == next && in(n.Source, source) {
					natted = binary.BigEndian.Uint32(netip.MustParseAddr(n.Translated).AsSlice())
				}
			}
			if natted == 0 && isPrivate(source) {
				return true, false, false
			}
			at = "internet"
			break
		}
		at = next
	}
	back := src
	if natted != 0 {
		back = natted
	}
	if at == "internet" {
		at = "edge"
	}
	seen = map[string]bool{}
	for {
		if seen[at] {
			return true, false, true
		}
		seen[at] = true
		d, _ := p.topo.Device(at)
		if d.Firewall && !state[at] {
			return true, false, false
		}
		if natted != 0 && back == natted && at == "edge" {
			back = src
		}
		next, bits, ok := p.nextHop(at, back)
		if a := p.attached(at, back); a >= 0 && (!ok || a >= bits) {
			return true, true, false
		}
		if !ok || next == "discard" || !p.linked(at, next) {
			return true, false, false
		}
		if next == "internet" {
			return true, outside && !isPrivate(back), false
		}
		at = next
	}
}

// shake makes a few random edits so that the comparison is also tried on broken networks.
func shake(r *rand.Rand, topo netmodel.Topology, c netmodel.Config) netmodel.Config {
	c = clone(c)
	prefixes := []string{"0.0.0.0/0", "10.0.0.0/8", "10.20.0.0/16", "10.20.16.0/20", "10.20.10.0/25", "10.30.0.0/16",
		"10.30.5.10/32", "10.10.10.128/25", "10.30.20.5/32", "203.0.113.0/24", "198.51.100.0/24", "192.0.2.10/32"}
	pick := func() string { return prefixes[r.IntN(len(prefixes))] }
	// A broad rule with a port range, matched before the written ones, makes port borders decide.
	if r.IntN(2) == 0 {
		lo := []int{1, 52, 400, 1000, 5000}[r.IntN(5)]
		c.Rules = append(c.Rules, netmodel.Rule{Device: []string{"fw", "edge"}[r.IntN(2)], Name: "ranged", Position: 1,
			Action: []string{"permit", "deny"}[r.IntN(2)], Source: "0.0.0.0/0", Destination: "0.0.0.0/0",
			Protocol: []string{"tcp", "udp"}[r.IntN(2)], Port: fmt.Sprintf("%d-%d", lo, lo+[]int{0, 1, 43, 500}[r.IntN(4)])})
	}
	for range 1 + r.IntN(4) {
		switch r.IntN(6) {
		case 0:
			c.Routes[r.IntN(len(c.Routes))].Destination = pick()
		case 1:
			x := &c.Routes[r.IntN(len(c.Routes))]
			d, _ := topo.Device(x.Device)
			hops := append([]string{"discard"}, d.Links...)
			x.NextHop = hops[r.IntN(len(hops))]
		case 2:
			x := &c.Rules[r.IntN(len(c.Rules))]
			x.Action = []string{"permit", "deny"}[r.IntN(2)]
			x.Position = r.IntN(220)
		case 3:
			x := &c.Rules[r.IntN(len(c.Rules))]
			x.Source, x.Destination = pick(), pick()
			x.Protocol = []string{"any", "tcp", "udp", "icmp"}[r.IntN(4)]
			x.Port = []string{"any", "53", "443", "1000-6000"}[r.IntN(4)]
		case 4:
			if len(c.NATs) > 0 {
				c.NATs[0].Source = pick()
			}
		case 5:
			c.Members[r.IntN(len(c.Members))].Enabled = r.IntN(2) == 0
		}
	}
	return c
}

// packet prefers the edges of prefixes, where a wrong split would show.
func packet(r *rand.Rand, c netmodel.Config, topo netmodel.Topology) engine.Packet {
	var prefixes []netip.Prefix
	for _, x := range c.Routes {
		prefixes = append(prefixes, netip.MustParsePrefix(x.Destination))
	}
	for _, x := range c.Rules {
		prefixes = append(prefixes, netip.MustParsePrefix(x.Source), netip.MustParsePrefix(x.Destination))
	}
	for _, d := range topo.Devices {
		for _, n := range d.Networks {
			for range 8 {
				prefixes = append(prefixes, netip.MustParsePrefix(n.CIDR))
			}
		}
	}
	any := func() uint32 {
		if r.IntN(10) == 0 {
			return r.Uint32()
		}
		p := prefixes[r.IntN(len(prefixes))].Masked()
		lo := binary.BigEndian.Uint32(p.Addr().AsSlice())
		size := uint64(1) << (32 - p.Bits())
		switch r.IntN(5) {
		case 0:
			return lo
		case 1:
			return lo + uint32(size-1)
		case 2:
			return lo - 1
		case 3:
			return lo + uint32(size)
		}
		return lo + uint32(r.Uint64N(size))
	}
	ports := []int{1, 2, 44, 45, 95, 400, 401, 443, 444, 501, 502, 900, 901, 1043, 1044, 1500, 1501, 5001, 5500, 5501, 0, 22, 52, 53, 54, 80, 443, 444, 999, 1000, 5432, 6000, 6001, 9100, 65535, r.IntN(65536)}
	return engine.Packet{Src: any(), Dst: any(), Proto: []string{"tcp", "udp", "icmp", "other"}[r.IntN(4)], Port: uint16(ports[r.IntN(len(ports))])}
}

// counted says whether a packet is one the comparison is about: from us or to us, across a device.
func counted(topo netmodel.Topology, p engine.Packet) bool {
	from := ""
	for _, d := range topo.Devices {
		for _, n := range d.Networks {
			if in(n.CIDR, p.Src) {
				from = n.CIDR
			}
		}
	}
	if from != "" {
		return !in(from, p.Dst)
	}
	return !isPrivate(p.Src) && isPrivate(p.Dst) || !isPrivate(p.Src) && in("192.0.2.10/32", p.Dst)
}

func TestNoPacketIsAnsweredDifferentlyByThePlainWalk(t *testing.T) {
	topo, written := base(t)
	r := rand.New(rand.NewPCG(7, 11))
	checked := 0
	for round := range 120 {
		before := written
		if round > 0 {
			before = shake(r, topo, written)
		}
		after := shake(r, topo, before)
		space, err := engine.Space(topo, before, after)
		if err != nil {
			t.Fatal(err)
		}
		b, a := plain{topo, before}, plain{topo, after}
		for range 600 {
			p := packet(r, after, topo)
			got, ok := space.Lookup(p)
			if !ok {
				if counted(topo, p) {
					t.Fatalf("round %d: %s -> %s was left out of the comparison", round, addr(p.Src), addr(p.Dst))
				}
				continue
			}
			checked++
			_, bc, _ := b.walk(p.Src, p.Dst, p.Proto, p.Port)
			aa, ac, al := a.walk(p.Src, p.Dst, p.Proto, p.Port)
			ba, _, _ := b.walk(p.Src, p.Dst, p.Proto, p.Port)
			want := engine.Verdict{ConnectedBefore: bc, ConnectedAfter: ac, ArrivedBefore: ba, ArrivedAfter: aa, LoopAfter: al}
			got.LoopBefore = false
			if got != want {
				t.Fatalf("round %d: %s -> %s %s %d: engine %+v, plain walk %+v", round, addr(p.Src), addr(p.Dst), p.Proto, p.Port, got, want)
			}
		}
	}
	if checked < 20000 {
		t.Fatalf("only %d packets were comparable", checked)
	}
}
