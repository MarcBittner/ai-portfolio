package estate

import (
	"slices"
	"testing"
)

func TestSharedDependencyRanksFirst(t *testing.T) {
	f := Sample().Findings()
	if f[0].ID != "aks-lending:second-site" {
		t.Fatalf("top finding = %s", f[0].ID)
	}
}

func TestRegionLossBeforeAndAfterFixes(t *testing.T) {
	e := Sample()
	for _, r := range e.Drill("eastus2")[:2] {
		if r.Down != -1 || r.Meets {
			t.Fatalf("%s should have no way back: %+v", r.Service, r)
		}
	}
	var all []string
	for _, f := range e.Findings() {
		all = append(all, f.ID)
	}
	fixed := e.With(all)
	for _, r := range fixed.Drill("eastus2") {
		if !r.Meets {
			t.Errorf("%s still misses its target: %+v", r.Service, r)
		}
	}
	if n := len(fixed.Findings()); n != 0 {
		t.Errorf("%d findings left after every fix", n)
	}
}

func TestWithLeavesTheOriginalAlone(t *testing.T) {
	e := Sample()
	before := slices.Clone(e.Components)
	e.With([]string{"aks-lending:second-site"})
	if !slices.Equal(before, e.Components) {
		t.Fatal("original estate changed")
	}
}

func TestZoneLossSparesZoneRedundantParts(t *testing.T) {
	for _, r := range Sample().Drill("zone:eastus2") {
		if r.Service == "Regulatory reporting" && r.Why != "restore Site-to-site VPN gateway" {
			t.Errorf("why = %q", r.Why)
		}
	}
}
