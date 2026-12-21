package mesh

import (
	"errors"
	"strings"
	"testing"
)

func TestIdempotentAddPeer(t *testing.T) {
	n := New()
	a, replay, err := n.AddPeer("k1", "depot-gw", "denver")
	if err != nil || replay {
		t.Fatalf("first call: %v replay=%v", err, replay)
	}
	b, replay, err := n.AddPeer("k1", "depot-gw", "denver")
	if err != nil || !replay || a.ID != b.ID {
		t.Fatalf("replay should return the same peer: %v %v %v", err, replay, b)
	}
	if len(n.Snapshot().Peers) != 6 {
		t.Fatalf("replay created a second peer")
	}
	if _, _, err := n.AddPeer("k1", "other-gw", "denver"); !errors.Is(err, ErrConflict) {
		t.Fatalf("same key, different body must conflict: %v", err)
	}
}

func TestAddPeerValidation(t *testing.T) {
	n := New()
	for _, name := range []string{"", "A", "bad name", "1abc"} {
		if _, _, err := n.AddPeer("", name, "x1"); !errors.Is(err, ErrInvalid) {
			t.Errorf("name %q accepted", name)
		}
	}
	if _, _, err := n.AddPeer("", "hq-gateway", "x1"); !errors.Is(err, ErrConflict) {
		t.Errorf("duplicate name accepted")
	}
}

func TestRouteAndReroute(t *testing.T) {
	n := New()
	r, _ := n.Route("p1", "p5")
	if !r.Reachable || r.LatencyMS != 70 {
		t.Fatalf("p1->p5 want 70ms over p3, got %+v", r)
	}
	n.SetState("p3", "down")
	r, _ = n.Route("p1", "p5")
	if !r.Reachable || r.LatencyMS != 75 || strings.Join(r.Path, ",") != "p1,p4,p5" {
		t.Fatalf("expected reroute via p4 at 75ms, got %+v", r)
	}
}

func TestPartitionCount(t *testing.T) {
	n := New()
	n.SetState("p1", "down")
	n.SetState("p4", "down")
	s := n.Snapshot()
	if s.Summary.Partitions != 2 {
		t.Fatalf("p2 alone, p3-p5 together = 2 partitions expected, got %d", s.Summary.Partitions)
	}
}

func TestRouteToDownPeer(t *testing.T) {
	n := New()
	n.SetState("p5", "down")
	r, _ := n.Route("p1", "p5")
	if r.Reachable || r.Why == "" {
		t.Fatalf("route to a down peer must be unreachable with a reason: %+v", r)
	}
	if _, err := n.Route("p1", "nope"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("unknown peer: %v", err)
	}
}

func TestPlanDeterministicAndUnmatched(t *testing.T) {
	a := PlanFor("Customers need an alert when a site goes offline")
	b := PlanFor("Customers need an alert when a site goes offline")
	if strings.Join(a.Matched, ",") != "alerting,access,outage" || strings.Join(a.API, "|") != strings.Join(b.API, "|") {
		t.Fatalf("unexpected plan: %+v", a)
	}
	if u := PlanFor("make it nicer"); len(u.Matched) != 0 || len(u.Questions) != 1 {
		t.Fatalf("unmatched text should ask a question: %+v", u)
	}
}
