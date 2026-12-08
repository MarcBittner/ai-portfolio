package core

import "testing"

func TestSeedPlan(t *testing.T) {
	d, o := Seed()
	p := Diff(d, o)
	apply, blocked := p.Pending()
	if apply != 6 || blocked != 1 {
		t.Fatalf("want 6 applicable and 1 blocked, got %d and %d: %+v", apply, blocked, p.Actions)
	}
	var bl Action
	for _, a := range p.Actions {
		if a.Blocked {
			bl = a
		}
	}
	if bl.Key != "peering/peer-acme-prod-globex" || bl.Reasons[0].Code != "PEER_UNAPPROVED" {
		t.Fatalf("wrong blocked action: %+v", bl)
	}
}

func TestApplyConverges(t *testing.T) {
	d, o := Seed()
	next, n := Apply(d, o, Diff(d, o))
	if n != 6 {
		t.Fatalf("applied %d", n)
	}
	again := Diff(d, next)
	if a, b := again.Pending(); a != 0 || b != 1 {
		t.Fatalf("after apply want 0 applicable, 1 blocked, got %d, %d", a, b)
	}
	if len(Diff(d, next).Actions) != 1 {
		t.Fatal("apply is not idempotent")
	}
}

func TestReachIsolation(t *testing.T) {
	d, o := Seed()
	next, _ := Apply(d, o, Diff(d, o))
	r := Reach(next)
	if !r["vpc-acme-prod|vpc-acme-dev"] || !r["vpc-acme-prod|vpc-shared-svc"] {
		t.Fatal("approved peerings must connect")
	}
	if r["vpc-acme-prod|vpc-globex"] || r["vpc-acme-dev|vpc-shared-svc"] {
		t.Fatal("unapproved or non-transitive paths must stay closed")
	}
}

func TestOverlapAndContainment(t *testing.T) {
	d, _ := Seed()
	d.Put(vpc("vpc-x", "acme", "10.1.128.0/17"))
	d.Put(r("subnet", "sn-x", "vpc", "vpc-acme-dev", "cidr", "10.9.0.0/24", "az", "az1"))
	codes := map[string]bool{}
	for _, v := range Check(d) {
		codes[v.Code] = true
	}
	if !codes["CIDR_OVERLAP"] || !codes["SUBNET_OUTSIDE_VPC"] {
		t.Fatalf("missing violations: %v", codes)
	}
}

func TestBGPChecks(t *testing.T) {
	d, _ := Seed()
	g := d["bgp/bgp-edge-1"]
	g.Attrs["asn"] = "15169"
	g.Attrs["max"] = "1"
	g.Attrs["prefixes"] = "10.1.0.0/16,10.1.1.0/24"
	d.Put(g)
	codes := map[string]bool{}
	for _, v := range Check(d) {
		codes[v.Code] = true
	}
	if !codes["BAD_ASN"] || !codes["PREFIX_LIMIT"] || codes["PREFIX_NOT_OWNED"] {
		t.Fatalf("unexpected: %v", codes)
	}
}

func TestEvalGate(t *testing.T) {
	if e := RunEval(); !e.Pass() {
		t.Fatalf("eval failed: %v", e.Fail)
	}
}

func TestJudgeReportsOnlyNewViolations(t *testing.T) {
	d, _ := Seed()
	_, v := Judge("ALLOW web-sg tcp 80 FROM 0.0.0.0/0", d)
	if !v.OK {
		t.Fatalf("pre-existing state must not be blamed on the change: %+v", v)
	}
	_, v = Judge("ALLOW bastion-sg tcp 22 FROM 0.0.0.0/0", d)
	if v.OK || v.Violations[0].Code != "OPEN_ADMIN_PORT" {
		t.Fatalf("got %+v", v)
	}
}

func TestDSLRejectsGarbage(t *testing.T) {
	d, _ := Seed()
	for _, l := range []string{"", "DROP TABLE", "ALLOW web-sg tcp x FROM 1.2.3.4/32", "PEER vpc-a vpc-b", "ALLOW web-sg tcp 80 FROM nonsense", "ADVERTISE nosuch 10.1.0.0/16"} {
		if _, err := ApplyDSL(l, d); err == nil {
			t.Errorf("accepted %q", l)
		}
	}
}

func TestChangeDoesNotMutateIntent(t *testing.T) {
	d, _ := Seed()
	before := d["bgp/bgp-edge-1"].Attrs["prefixes"]
	if _, v := Judge("ADVERTISE bgp-edge-1 10.9.0.0/16", d); v.OK {
		t.Fatal("foreign prefix must be blocked")
	}
	if d["bgp/bgp-edge-1"].Attrs["prefixes"] != before {
		t.Fatal("Judge mutated the caller's intent")
	}
}
