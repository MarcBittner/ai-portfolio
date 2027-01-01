package lab

import (
	"context"
	"fmt"
	"testing"

	"controller-crash-point-lab/internal/controller"
)

var guardSwitches = map[string]func(*controller.Guards){
	"claim first":   func(g *controller.Guards) { g.ClaimFirst = false },
	"version check": func(g *controller.Guards) { g.VersionCheck = false },
	"fence":         func(g *controller.Guards) { g.Fence = false },
	"live check":    func(g *controller.Guards) { g.LiveCheck = false },
}

// Two orders wait for the servers of a cluster that leaves.
func twoWaiting() Scenario {
	return Scenario{
		Machines: []Machine{{Name: "m01", Rack: "r1"}, {Name: "m02", Rack: "r2"}, {Name: "m03", Rack: "r3"}},
		Clusters: []Cluster{
			{Name: "old", Spec: spec("larkspur", 1, 1), Then: "delete"},
			{Name: "one", Spec: spec("quillfin", 1, 0)},
			{Name: "two", Spec: spec("tamarind", 1, 0)},
		},
	}
}

func TestTheFourGuardsAreEnoughAndEachIsNeeded(t *testing.T) {
	if r := explore(t, twoWaiting(), controller.AllGuards()); r.BadRuns != 0 {
		t.Fatalf("with all four guards %d of %d runs end in harm", r.BadRuns, r.Runs)
	}
	for name, off := range guardSwitches {
		g := controller.AllGuards()
		off(&g)
		if r := explore(t, twoWaiting(), g); r.BadRuns == 0 {
			t.Errorf("without %q no run ends in harm, so the guard would not be needed", name)
		}
	}
}

// A frozen leader that checks the claim first is still wrong: the check is old when it wakes.
func TestALiveCheckDoesNotReplaceTheFence(t *testing.T) {
	g := controller.AllGuards()
	g.Fence = false
	run, err := Replay(context.Background(), InMemory, oneServer(), g, Schedule{Write: 1, Fault: Freeze, Wake: Settled})
	if err != nil {
		t.Fatal(err)
	}
	want := "m01 was wiped on behalf of larkspur while it belonged to quillfin."
	if len(run.Harms) == 0 || run.Harms[0].Text != want {
		t.Fatalf("harms: %+v", run.Harms)
	}
	g.Fence = true
	run, err = Replay(context.Background(), InMemory, oneServer(), g, Schedule{Write: 1, Fault: Freeze, Wake: Settled})
	if err != nil {
		t.Fatal(err)
	}
	refused := false
	for _, s := range run.Steps {
		refused = refused || s.Leader == 1 && s.Error != ""
	}
	if len(run.Harms) != 0 || !refused {
		t.Fatalf("the gateway should have refused the old leader: %+v", run)
	}
}

// A repair that has to wait for a server must not hold up the server the customer ordered: the
// faulty one still runs, so the one free server completes the order.
func TestGrowingDoesNotWaitForARepair(t *testing.T) {
	s := Scenario{
		Machines: []Machine{{Name: "m01", Rack: "r1", Faulty: true}, {Name: "m02", Rack: "r2"}},
		Clusters: []Cluster{{Name: "one", Spec: spec("larkspur", 1, 0), Then: "workers", Workers: 1}},
	}
	if r := explore(t, s, controller.AllGuards()); r.BadRuns != 0 {
		t.Fatalf("%d of %d runs end in harm", r.BadRuns, r.Runs)
	}
}

// m04 is given back as a worker and comes back to the same cluster as its control plane server. An
// old cache still calls it a surplus worker, so the live check has to look at the role as well.
func TestALiveCheckSeesThatAServerHasANewRole(t *testing.T) {
	s := Scenario{
		Machines: []Machine{{Name: "m01", Rack: "r1", Faulty: true}, {Name: "m02", Rack: "r2"}, {Name: "m03", Rack: "r3"}, {Name: "m04", Rack: "r2"}},
		Clusters: []Cluster{{Name: "one", Spec: spec("larkspur", 1, 3), Then: "workers", Workers: 1}},
	}
	if r := explore(t, s, controller.AllGuards()); r.BadRuns != 0 {
		t.Fatalf("%d of %d runs end in harm: %+v", r.BadRuns, r.Runs, r.Kinds)
	}
}

// Two servers need repair and a crash leaves room for one replacement. Once that one runs, one of
// the faulty servers has to go, or the cluster keeps more than it ordered.
func TestAFaultyServerGoesWhenItsOwnReplacementRuns(t *testing.T) {
	s := Scenario{
		Clusters: []Cluster{
			{Name: "one", Spec: spec("larkspur", 1, 2), Then: "keep"},
			{Name: "two", Spec: spec("quillfin", 1, 0), Then: "workers", Workers: 1},
		},
	}
	for i, rack := range []string{"r1", "r1", "r3", "r1", "r2", "r1"} {
		s.Machines = append(s.Machines, Machine{Name: fmt.Sprintf("m%02d", i+1), Rack: rack, Faulty: i == 2 || i == 4})
	}
	if r := explore(t, s, controller.AllGuards()); r.BadRuns != 0 {
		t.Fatalf("%d of %d runs end in harm: %+v", r.BadRuns, r.Runs, r.Kinds)
	}
}
