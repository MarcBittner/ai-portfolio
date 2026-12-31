package netplan

import (
	"net/netip"
	"strings"
	"testing"
)

func fleet(t *testing.T, s string) []Network {
	t.Helper()
	f, err := ParseFleet(s)
	if err != nil {
		t.Fatal(err)
	}
	return f
}

func TestAllocateNeverOverlaps(t *testing.T) {
	f := fleet(t, SampleFleet)
	for i, c := range []string{"aws", "azure", "gcp", "aws", "azure"} {
		p, err := Allocate(Request{Name: "new-" + string(rune('a'+i)), Cloud: c, Nodes: 30 * (i + 1), PodsPerNode: 110, Growth: 50}, f)
		if err != nil {
			t.Fatal(err)
		}
		for _, n := range f {
			for _, a := range []netip.Prefix{n.Nodes, n.Pods} {
				if a.IsValid() && (a.Overlaps(p.Network.Nodes) || a.Overlaps(p.Network.Pods)) {
					t.Fatalf("%s collides with %s of %s", p.Line, a, n.Name)
				}
			}
		}
		f = append(f, p.Network)
	}
}

func TestSubnetCountsReservedAddresses(t *testing.T) {
	for _, c := range []struct {
		cloud string
		nodes int
		bits  int
	}{{"aws", 251, 24}, {"aws", 252, 23}, {"gcp", 252, 24}, {"azure", 1, 29}, {"aws", 1, 28}} {
		p, err := Allocate(Request{Name: "one", Cloud: c.cloud, Nodes: c.nodes, PodsPerNode: 110}, nil)
		if err != nil || p.Network.Nodes.Bits() != c.bits {
			t.Errorf("%+v: got %v %v", c, p.Network.Nodes, err)
		}
	}
}

func TestAllocateNamesTheField(t *testing.T) {
	_, err := Allocate(Request{Name: "x1", Cloud: "aws", Nodes: 4000, PodsPerNode: 250, Growth: 300}, nil)
	if err == nil || !strings.HasPrefix(err.Error(), "pods_per_node:") {
		t.Fatal(err)
	}
	if _, err = ParseFleet("a aws 10.0.0.1/24"); err == nil || !strings.Contains(err.Error(), "line 1, node-cidr") {
		t.Fatal(err)
	}
}

func TestOverlapSaysWhetherPeered(t *testing.T) {
	got := Overlaps(fleet(t, SampleFleet))
	if len(got) != 1 || !got[0].Peered || got[0].B != "legacy-billing" {
		t.Fatalf("%+v", got)
	}
}

func TestScenariosStopWhereTheyShould(t *testing.T) {
	want := map[string]string{"return": "route for the reply", "priority": "inbound rule at the destination", "mtu": "size on the link", "asym": "same way back"}
	for _, s := range Scenarios {
		r, err := Trace(s.Text)
		if err != nil || r.Delivered || r.Verdict != "Stops at: "+want[s.ID] || r.Fix == "" {
			t.Errorf("%s: %+v %v", s.ID, r, err)
		}
	}
	fixed := strings.Replace(Scenarios[2].Text, "tcp 443 1450", "tcp 443 1377", 1)
	if r, err := Trace(fixed); err != nil || !r.Delivered {
		t.Errorf("1377 + 50 + 73 fits 1500: %+v %v", r, err)
	}
}
