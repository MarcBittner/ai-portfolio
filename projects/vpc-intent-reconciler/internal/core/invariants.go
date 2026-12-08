package core

import (
	"fmt"
	"net/netip"
	"strconv"
)

type Violation struct {
	Code string `json:"code"`
	Key  string `json:"key"`
	Msg  string `json:"msg"`
}

var adminPorts = map[int]string{22: "ssh", 3389: "rdp", 5432: "postgres", 3306: "mysql", 6379: "redis", 27017: "mongodb"}

func overlaps(a, b netip.Prefix) bool { return a.Overlaps(b) }

func prefixOf(s string) (netip.Prefix, bool) {
	p, err := netip.ParsePrefix(s)
	return p.Masked(), err == nil
}

func isPrivateASN(n uint64) bool {
	return (n >= 64512 && n <= 65534) || (n >= 4200000000 && n <= 4294967294)
}

// Check evaluates every invariant on a state. Violations name the resource that must not be applied.
func Check(s State) []Violation {
	var v []Violation
	add := func(code string, r Res, f string, a ...any) {
		v = append(v, Violation{code, r.Key(), fmt.Sprintf(f, a...)})
	}
	vpcs := s.ofKind("vpc")
	tenantNets := map[string][]netip.Prefix{}
	for i, a := range vpcs {
		pa, ok := prefixOf(a.Attrs["cidr"])
		if !ok {
			add("BAD_CIDR", a, "%s has an invalid CIDR %q", a.ID, a.Attrs["cidr"])
			continue
		}
		tenantNets[a.Attrs["tenant"]] = append(tenantNets[a.Attrs["tenant"]], pa)
		for _, b := range vpcs[:i] {
			if pb, ok := prefixOf(b.Attrs["cidr"]); ok && a.Attrs["domain"] == b.Attrs["domain"] && overlaps(pa, pb) {
				add("CIDR_OVERLAP", a, "%s %s overlaps %s %s in routing domain %s", a.ID, pa, b.ID, pb, a.Attrs["domain"])
			}
		}
	}
	subs := s.ofKind("subnet")
	for i, a := range subs {
		vpc, has := s["vpc/"+a.Attrs["vpc"]]
		pa, ok := prefixOf(a.Attrs["cidr"])
		switch {
		case !has:
			add("UNKNOWN_VPC", a, "subnet %s references unknown vpc %s", a.ID, a.Attrs["vpc"])
			continue
		case !ok:
			add("BAD_CIDR", a, "subnet %s has an invalid CIDR", a.ID)
			continue
		}
		if pv, ok := prefixOf(vpc.Attrs["cidr"]); ok && !(pv.Contains(pa.Addr()) && pa.Bits() >= pv.Bits()) {
			add("SUBNET_OUTSIDE_VPC", a, "subnet %s %s is outside %s %s", a.ID, pa, vpc.ID, pv)
		}
		for _, b := range subs[:i] {
			if pb, ok := prefixOf(b.Attrs["cidr"]); ok && a.Attrs["vpc"] == b.Attrs["vpc"] && overlaps(pa, pb) {
				add("SUBNET_OVERLAP", a, "subnet %s %s overlaps %s %s", a.ID, pa, b.ID, pb)
			}
		}
	}
	for _, r := range s.ofKind("rule") {
		if _, has := s["vpc/"+r.Attrs["vpc"]]; !has {
			add("UNKNOWN_VPC", r, "rule %s references unknown vpc %s", r.ID, r.Attrs["vpc"])
		}
		src, ok := prefixOf(r.Attrs["source"])
		if !ok {
			add("BAD_CIDR", r, "rule %s has an invalid source %q", r.ID, r.Attrs["source"])
			continue
		}
		port, _ := strconv.Atoi(r.Attrs["port"])
		if src.Bits() == 0 {
			if name, admin := adminPorts[port]; admin {
				add("OPEN_ADMIN_PORT", r, "%s opens %s (%d) to the whole internet", r.Attrs["sg"], name, port)
			} else if port == 0 || r.Attrs["proto"] == "all" {
				add("OPEN_ANY", r, "%s allows every port from the whole internet", r.Attrs["sg"])
			}
		}
	}
	for _, p := range s.ofKind("peering") {
		a, okA := s["vpc/"+p.Attrs["a"]]
		b, okB := s["vpc/"+p.Attrs["b"]]
		if !okA || !okB {
			add("UNKNOWN_VPC", p, "peering %s references a vpc that does not exist", p.ID)
			continue
		}
		if a.Attrs["tenant"] != b.Attrs["tenant"] {
			approved := map[string]bool{}
			for _, t := range splitList(p.Attrs["approved"]) {
				approved[t] = true
			}
			for _, t := range []string{a.Attrs["tenant"], b.Attrs["tenant"]} {
				if !approved[t] {
					add("PEER_UNAPPROVED", p, "peering %s crosses tenants %s and %s but %s has not approved it", p.ID, a.Attrs["tenant"], b.Attrs["tenant"], t)
				}
			}
		}
		pa, _ := prefixOf(a.Attrs["cidr"])
		pb, _ := prefixOf(b.Attrs["cidr"])
		if overlaps(pa, pb) {
			add("PEER_OVERLAP", p, "peered vpcs %s and %s have overlapping address space", a.ID, b.ID)
		}
	}
	for _, g := range s.ofKind("bgp") {
		vpc, has := s["vpc/"+g.Attrs["vpc"]]
		if !has {
			add("UNKNOWN_VPC", g, "bgp session %s references unknown vpc %s", g.ID, g.Attrs["vpc"])
			continue
		}
		if asn, err := strconv.ParseUint(g.Attrs["asn"], 10, 32); err != nil || !isPrivateASN(asn) {
			add("BAD_ASN", g, "session %s uses ASN %q, not in a private range", g.ID, g.Attrs["asn"])
		}
		prefixes := splitList(g.Attrs["prefixes"])
		if max, _ := strconv.Atoi(g.Attrs["max"]); max > 0 && len(prefixes) > max {
			add("PREFIX_LIMIT", g, "session %s advertises %d prefixes, limit %d", g.ID, len(prefixes), max)
		}
		for _, ps := range prefixes {
			p, ok := prefixOf(ps)
			owned := false
			for _, n := range tenantNets[vpc.Attrs["tenant"]] {
				owned = owned || (ok && n.Contains(p.Addr()) && p.Bits() >= n.Bits())
			}
			if !owned {
				add("PREFIX_NOT_OWNED", g, "session %s advertises %s, which tenant %s does not own", g.ID, ps, vpc.Attrs["tenant"])
			}
		}
	}
	return v
}
