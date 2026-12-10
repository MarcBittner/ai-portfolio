package ctl

import "testing"

func ring() []Link {
	return []Link{
		{ID: "ab", A: "A", B: "B", BaseMs: 10, CapGbps: 100, LoadGbps: 30},
		{ID: "bc", A: "B", B: "C", BaseMs: 10, CapGbps: 100, LoadGbps: 20},
		{ID: "ca", A: "C", B: "A", BaseMs: 10, CapGbps: 100, LoadGbps: 20},
		{ID: "cd", A: "C", B: "D", BaseMs: 10, CapGbps: 100, LoadGbps: 5},
	}
}

func feed(c *Controller, from, n int, id string, s Sample) int {
	for i := 0; i < n; i++ {
		c.Step(from+i, map[string]Sample{id: s})
	}
	return from + n
}

var slow = Sample{Ms: 40}
var fine = Sample{Ms: 10}

func TestDrainNeedsConsecutiveBadProbes(t *testing.T) {
	c := New(DefaultPolicy(), ring())
	feed(c, 1, 2, "ab", slow)
	if c.State("ab") != Suspect {
		t.Fatalf("after two bad probes: %s", c.State("ab"))
	}
	feed(c, 3, 1, "ab", slow)
	if c.State("ab") != Drained {
		t.Fatalf("after three: %s", c.State("ab"))
	}
	if l := c.Loads(); l["ab"] != 0 || l["bc"] != 50 || l["ca"] != 50 {
		t.Fatalf("traffic not moved to detour: %v", l)
	}
}

func TestLossAloneCounts(t *testing.T) {
	c := New(DefaultPolicy(), ring())
	feed(c, 1, 3, "ab", Sample{Ms: 10, LossPct: 3})
	if c.State("ab") != Drained {
		t.Fatalf("got %s", c.State("ab"))
	}
}

func TestOnlyPathIsHeldAndPaged(t *testing.T) {
	c := New(DefaultPolicy(), ring())
	feed(c, 1, 3, "cd", slow)
	if c.State("cd") != Held || c.Audit[len(c.Audit)-1].Action != "page" {
		t.Fatalf("got %s %+v", c.State("cd"), c.Audit)
	}
}

func TestOverloadingDetourIsRefused(t *testing.T) {
	links := ring()
	links[1].LoadGbps = 70
	c := New(DefaultPolicy(), links)
	feed(c, 1, 3, "ab", slow)
	if c.State("ab") != Held {
		t.Fatalf("got %s", c.State("ab"))
	}
}

func TestRestoreHysteresisAndFlapBackoff(t *testing.T) {
	c := New(DefaultPolicy(), ring())
	n := feed(c, 1, 3, "ab", slow)
	n = feed(c, n, 4, "ab", fine)
	if c.State("ab") != Probation {
		t.Fatalf("got %s", c.State("ab"))
	}
	n = feed(c, n, 1, "ab", slow)
	n = feed(c, n, 7, "ab", fine)
	if c.State("ab") != Drained {
		t.Fatalf("flap should double the wait, got %s", c.State("ab"))
	}
	n = feed(c, n, 1, "ab", fine)
	feed(c, n, 8, "ab", fine)
	if c.State("ab") != Healthy {
		t.Fatalf("got %s", c.State("ab"))
	}
}

func TestChainDetectsEditAndRemoval(t *testing.T) {
	c := New(DefaultPolicy(), ring())
	n := feed(c, 1, 3, "ab", slow)
	feed(c, n, 8, "ab", fine)
	if VerifyChain(c.Audit) != -1 {
		t.Fatal("fresh chain should verify")
	}
	edited := append([]Event{}, c.Audit...)
	edited[1].Reason = "approved"
	if VerifyChain(edited) != 1 {
		t.Fatal("edit not detected")
	}
	cut := append(append([]Event{}, c.Audit[:1]...), c.Audit[2:]...)
	if VerifyChain(cut) != 1 {
		t.Fatal("removal not detected")
	}
}
