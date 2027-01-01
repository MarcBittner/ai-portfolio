package lab

import (
	"context"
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
