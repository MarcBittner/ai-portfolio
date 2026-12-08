package fleet

import (
	"strings"
	"testing"
)

func TestSeedIsClean(t *testing.T) {
	c := Seed()
	if v := c.Check(); len(v) != 0 {
		t.Fatalf("%+v", v)
	}
	if len(c.Assign) != 17 {
		t.Fatalf("placed %d", len(c.Assign))
	}
}

func TestPlacementStable(t *testing.T) {
	a, b := Seed(), Seed()
	for k, v := range a.Assign {
		if b.Assign[k] != v {
			t.Fatal("placement is not deterministic")
		}
	}
}

func TestNodeLossMovesOnlyItsInstances(t *testing.T) {
	c := Seed()
	victim := "n5"
	on := nodeInsts(c, victim)
	d := c.Clone()
	d.Node(victim).Up = false
	d.Place()
	diff := Compare(c, d)
	if len(diff.Moved) != len(on) {
		t.Fatalf("moved %d, node ran %d", len(diff.Moved), len(on))
	}
	for _, m := range diff.Moved {
		if m.From != victim {
			t.Fatalf("moved off a healthy node: %+v", m)
		}
	}
}

func TestDedicatedNodesAreExclusive(t *testing.T) {
	c := Seed()
	for _, n := range c.Nodes {
		l := c.loads()[n.ID]
		if len(l.tenants) > 1 && (l.tenants["t-initech"] || l.tenants["t-umbrella"]) {
			t.Fatalf("%s shares a dedicated tenant's node", n.ID)
		}
	}
}

func TestNoTwoReplicasOnOneNode(t *testing.T) {
	for _, s := range Scenarios() {
		seen := map[string]bool{}
		for k, nid := range s.Cluster().Assign {
			w, _ := splitKey(k)
			if seen[w+nid] {
				t.Fatalf("%s: %s twice on %s", s.ID, w, nid)
			}
			seen[w+nid] = true
		}
	}
}

func TestEveryScenarioStartsBrokenOrHealedAsClassified(t *testing.T) {
	for _, s := range Scenarios() {
		broken := len(s.Cluster().Check()) > 0
		if want := s.Class != "node_loss"; broken != want {
			t.Errorf("%s: broken=%v want %v", s.ID, broken, want)
		}
	}
}

func TestEval(t *testing.T) {
	r := Eval()
	if !r.Pass {
		t.Fatal("\n" + r.Text())
	}
}

func TestJudgeRejectsHallucinatedAndHarmful(t *testing.T) {
	s, _ := Find("zone-outage-c")
	c := s.Cluster()
	for _, a := range badProposals(c) {
		if v := Judge(c, a); v.OK {
			t.Errorf("%s accepted: %s", a, v.Reason)
		}
	}
	if v := Judge(c, Rules(c)); !v.OK {
		t.Fatalf("rule action rejected: %s", v.Reason)
	}
}

func TestJudgeDoesNotMutate(t *testing.T) {
	c := Seed()
	before := len(c.Assign)
	Judge(c, Action{Kind: "drain", Target: "n1"})
	if len(c.Assign) != before || c.Node("n1").Cordoned {
		t.Fatal("input mutated")
	}
}

func TestBlastRadiusLimit(t *testing.T) {
	c := Seed()
	big := Action{Kind: "isolate", Target: "t-globex"}
	if v := Judge(c, big); v.OK && v.Diff.Blast() > MaxBlast {
		t.Fatal("accepted beyond limit")
	}
}

func TestParseAction(t *testing.T) {
	a, err := ParseAction("Here you go\nACTION: scale t-acme/github-mcp 5\n")
	if err != nil || a != (Action{"scale", "t-acme/github-mcp", 5}) {
		t.Fatalf("%+v %v", a, err)
	}
	for _, bad := range []string{"", "restart it all", "scale t-acme/github-mcp", "drain"} {
		if _, err := ParseAction(bad); err == nil {
			t.Errorf("%q parsed", bad)
		}
	}
}

func TestReplayRefusesUnsafe(t *testing.T) {
	s, _ := Find("zone-outage-c")
	if _, err := s.WithApplied([]string{"drain n1"}); err == nil {
		t.Fatal("unsafe action replayed")
	}
}

func TestExport(t *testing.T) {
	c := Seed()
	n, tf := Nomad(c), Terraform(c)
	for _, w := range []string{`job "t-acme-github-mcp"`, `distinct_hosts`, `value     = "t-initech"`, `count = 3`} {
		if !strings.Contains(n, w) {
			t.Errorf("nomad missing %s", w)
		}
	}
	if !strings.Contains(tf, `pool = "t-umbrella"`) || !strings.Contains(tf, `for_each`) {
		t.Error("terraform missing pool or for_each")
	}
}

func TestHeadroomFlagsFragileNode(t *testing.T) {
	c := Seed()
	c.Node("n1").Up, c.Node("n2").Up, c.Node("n3").Up, c.Node("n4").Up = false, false, false, false
	c.Place()
	if len(c.Headroom()) == 0 {
		t.Fatal("expected fragile nodes with four of nine down")
	}
}
