package lab

import (
	"context"
	"reflect"
	"testing"

	"controller-crash-point-lab/api/v1alpha1"
	"controller-crash-point-lab/internal/controller"
)

// One server, one customer leaving, one arriving. Small enough to work out on paper.
func oneServer() Scenario {
	return Scenario{
		Machines: []Machine{{Name: "m01", Rack: "r1"}},
		Clusters: []Cluster{
			{Name: "old", Spec: spec("larkspur", 1, 0), Then: "delete"},
			{Name: "young", Spec: spec("quillfin", 1, 0)},
		},
	}
}

func spec(customer string, cp, workers int) v1alpha1.TenantClusterSpec {
	return v1alpha1.TenantClusterSpec{Customer: customer, Version: "v1.34", ControlPlanes: cp, Workers: workers}
}

func explore(t *testing.T, s Scenario, g controller.Guards) *Report {
	t.Helper()
	r, err := Explore(context.Background(), InMemory, s, g, nil)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

// harmed lists the 1-based writes at which the fault ends in harm.
func harmed(r *Report, f Fault) []int {
	var out []int
	for _, c := range r.Cells {
		if c.Fault == f && c.Harm != nil {
			out = append(out, c.Write)
		}
	}
	return out
}

func TestUndisturbedRunOfOneServer(t *testing.T) {
	r := explore(t, oneServer(), controller.AllGuards())
	want := []string{
		"Wipe m01",
		"Add the finalizer to young",
		"Report young: WaitingForServers, 0 of 1 ready",
		"Give up the claim on m01",
		"Remove the finalizer from old",
		"Claim m01 for young",
		"Put m01 on quillfin's network",
		"Install m01 for quillfin",
		"Report young: Provisioning, 0 of 1 ready",
		"Report young: Ready, 1 of 1 ready",
	}
	var got []string
	for _, w := range r.Writes {
		got = append(got, w.Text)
	}
	if !reflect.DeepEqual(got, want) {
		t.Fatalf("writes:\n got %q\nwant %q", got, want)
	}
	if r.Harmful != 0 {
		t.Fatalf("with every guard on, %d cells end in harm: %+v", r.Harmful, r.Cells)
	}
}

func TestEachGuardOffByHand(t *testing.T) {
	type want map[Fault][]int
	cases := []struct {
		name string
		off  func(*controller.Guards)
		want want
	}{
		// The old leader wakes when quillfin runs on m01. Write 1 wipes it. Writes 7 and 8 both end
		// in a second install. Write 4 is refused by the API server: its resourceVersion is old.
		{"no fence", func(g *controller.Guards) { g.Fence = false }, want{Freeze: {1, 7, 8}}},
		// From write 6 on m01 is quillfin's, but the old cache still says larkspur's, so it is wiped.
		{"no live check", func(g *controller.Guards) { g.LiveCheck = false }, want{OldCache: {6, 7, 8, 9, 10}}},
		// The blind write of 4 takes the claim away from quillfin's running server.
		{"no version check", func(g *controller.Guards) { g.VersionCheck = false }, want{Freeze: {4}}},
		// With one waiting customer the next pass picks the same server again, so nothing is lost.
		{"claim last", func(g *controller.Guards) { g.ClaimFirst = false }, want{}},
	}
	for _, c := range cases {
		t.Run(c.name, func(t *testing.T) {
			g := controller.AllGuards()
			c.off(&g)
			r := explore(t, oneServer(), g)
			for _, f := range Faults {
				if got := harmed(r, f); !reflect.DeepEqual(got, c.want[f]) {
					t.Errorf("%s: harm at writes %v, worked out by hand %v", f, got, c.want[f])
				}
			}
		})
	}
}
