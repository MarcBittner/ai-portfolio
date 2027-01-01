package engine

import (
	"slices"
	"sort"

	"cutoffcheck/internal/netmodel"
)

// Pieces is all traffic, cut at every border that a rule, route, network or connection of
// either network names. Nothing inside one piece can be told apart, so one packet of it
// answers for all of it.
type Pieces struct {
	before, after *Net
	// Starts of the address ranges and port ranges.
	addrs []uint32
	ports []int
	// Protocol and port ranges that occur: "icmp" and "other" have no ports.
	services []service
}

type service struct {
	proto  string
	lo, hi int
}

// Verdict is what happens to one packet in the two networks.
type Verdict struct {
	ArrivedBefore, ArrivedAfter     bool
	ConnectedBefore, ConnectedAfter bool
	LoopBefore, LoopAfter           bool
}

func Space(topo netmodel.Topology, before, after netmodel.Config) (*Pieces, error) {
	b, err := Build(topo, before)
	if err != nil {
		return nil, err
	}
	a, err := Build(topo, after)
	if err != nil {
		return nil, err
	}
	s := &Pieces{before: b, after: a}
	addrs := map[uint32]bool{0: true}
	cut := func(r span) {
		addrs[r.lo] = true
		if r.hi != ^uint32(0) {
			addrs[r.hi+1] = true
		}
	}
	portCuts := map[int]bool{0: true}
	cutPorts := func(lo, hi int) {
		portCuts[lo] = true
		if hi < 65535 {
			portCuts[hi+1] = true
		}
	}
	for _, r := range private {
		cut(r)
	}
	for _, n := range []*Net{b, a} {
		for _, d := range n.devices {
			for _, r := range d.routes {
				cut(r.dst)
			}
			for _, r := range d.rules {
				cut(r.src)
				cut(r.dst)
				cutPorts(r.lo, r.hi)
			}
			for _, w := range d.networks {
				cut(w.span)
			}
			for _, m := range d.members {
				cut(span{m.vip, m.vip})
				cutPorts(m.Port, m.Port)
			}
			for _, x := range d.nats {
				cut(x.src)
				cut(span{x.to, x.to})
			}
		}
	}
	for _, c := range topo.Connections {
		for _, p := range []string{c.Source, c.Destination} {
			r, _, err := prefix(p)
			if err != nil {
				return nil, err
			}
			cut(r)
		}
		cutPorts(c.Port, c.Port)
	}
	for _, p := range []string{topo.Database, topo.DatabaseUser} {
		r, _, err := prefix(p)
		if err != nil {
			return nil, err
		}
		cut(r)
	}
	for v := range addrs {
		s.addrs = append(s.addrs, v)
	}
	slices.Sort(s.addrs)
	for v := range portCuts {
		s.ports = append(s.ports, v)
	}
	slices.Sort(s.ports)
	for _, proto := range []string{"tcp", "udp"} {
		for i, lo := range s.ports {
			hi := 65535
			if i+1 < len(s.ports) {
				hi = s.ports[i+1] - 1
			}
			s.services = append(s.services, service{proto, lo, hi})
		}
	}
	s.services = append(s.services, service{"icmp", 0, 65535}, service{"other", 0, 65535})
	return s, nil
}

func (s *Pieces) addr(i int) span {
	hi := ^uint32(0)
	if i+1 < len(s.addrs) {
		hi = s.addrs[i+1] - 1
	}
	return span{s.addrs[i], hi}
}

// counted leaves out what never crosses our devices: a network talking to itself, the
// internet talking to the internet, and private sources that sit nowhere.
func (s *Pieces) counted(src, dst uint32) bool {
	at, outside, ok := s.after.origin(src)
	if !ok {
		return false
	}
	if !outside {
		a, _ := s.after.devices[at].connected(src)
		return !a.has(dst)
	}
	if isPrivate(dst) {
		return true
	}
	for _, n := range []*Net{s.before, s.after} {
		for _, d := range n.devices {
			for _, x := range d.nats {
				if x.to == dst {
					return true
				}
			}
		}
	}
	return false
}

func verdict(b, a Trace) Verdict {
	return Verdict{b.Arrived, a.Arrived, b.Connected, a.Connected, b.Loop(), a.Loop()}
}

// Lookup finds the piece a packet belongs to and answers for the piece.
func (s *Pieces) Lookup(p Packet) (Verdict, bool) {
	at := func(v uint32) uint32 {
		return s.addrs[sort.Search(len(s.addrs), func(i int) bool { return s.addrs[i] > v })-1]
	}
	q := Packet{Src: at(p.Src), Dst: at(p.Dst), Proto: p.Proto}
	if p.Proto == "tcp" || p.Proto == "udp" {
		q.Port = uint16(s.ports[sort.SearchInts(s.ports, int(p.Port)+1)-1])
	}
	if !s.counted(q.Src, q.Dst) {
		return Verdict{}, false
	}
	return verdict(s.before.walk(q, false), s.after.walk(q, false)), true
}

// each visits every piece once, with its first packet.
func (s *Pieces) each(visit func(src, dst span, sv service, p Packet)) {
	for i := range s.addrs {
		src := s.addr(i)
		if _, _, ok := s.after.origin(src.lo); !ok {
			continue
		}
		for j := range s.addrs {
			dst := s.addr(j)
			if !s.counted(src.lo, dst.lo) {
				continue
			}
			for _, sv := range s.services {
				p := Packet{src.lo, dst.lo, sv.proto, 0}
				if sv.proto == "tcp" || sv.proto == "udp" {
					p.Port = uint16(sv.lo)
				}
				visit(src, dst, sv, p)
			}
		}
	}
}
