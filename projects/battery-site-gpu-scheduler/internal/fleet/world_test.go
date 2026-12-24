package fleet

import (
	"strings"
	"testing"
)

func TestPlanRefusesASiteWithFreeGPUsButNoPower(t *testing.T) {
	w := New()
	p := w.Plan(16, 6)
	if p.CountOnly == "" || p.CountOnlyShort == "" || p.CountOnly == p.Chosen {
		t.Fatalf("expected the GPU-count choice to break a power limit: %+v", p)
	}
}

func TestPlacementHoldsThePowerLimit(t *testing.T) {
	w := New()
	for range 8 {
		w.Submit("acre", "batch", 8, 4)
	}
	for range 24 {
		w.Advance()
		for _, s := range w.Sites {
			if s.Last.ShortfallKW > 0.05 {
				t.Fatalf("%s short %.1f kW", s.ID, s.Last.ShortfallKW)
			}
			if s.SoCKWh < s.ReserveKWh()-0.001 {
				t.Fatalf("%s battery under reserve", s.ID)
			}
		}
	}
}

func TestFaultyNodesNeverServeUntilRepaired(t *testing.T) {
	w := New()
	if err := w.BringUp("storage"); err != nil {
		t.Fatal(err)
	}
	if w.serving("storage") != 4 || !w.node("storage-n04").Quarantined || w.node("storage-n04").Stage != 2 || w.node("storage-n05").Stage != 3 {
		t.Fatalf("gates: %+v %+v", w.node("storage-n04"), w.node("storage-n05"))
	}
	if w.Provision("storage-n04") == nil {
		t.Fatal("a quarantined node advanced")
	}
	if err := w.Repair("storage-n04"); err != nil {
		t.Fatal(err)
	}
	if err := w.BringUp("storage"); err != nil || w.serving("storage") != 5 {
		t.Fatal(err, w.serving("storage"))
	}
}

func TestLostSiteMovesItsJobs(t *testing.T) {
	w := New()
	from := w.Jobs[0].Site
	if err := w.Inject(from, "link"); err != nil {
		t.Fatal(err)
	}
	if w.Jobs[0].Site == from {
		t.Fatal("job stayed on an unreachable site")
	}
	found := false
	for _, a := range w.Alerts() {
		found = found || a.Name == "SiteUnreachable"
	}
	if !found {
		t.Fatal("no alert")
	}
}

func TestAuditChainCatchesAnEdit(t *testing.T) {
	w := New()
	if Verify(w.Audit) != 0 {
		t.Fatal("fresh chain broken")
	}
	w.Audit[1].Detail = "nothing happened"
	if Verify(w.Audit) != w.Audit[1].Seq {
		t.Fatal("edit not caught")
	}
	if !strings.Contains(PrometheusRules(), "alert: CoolingOverdraw") {
		t.Fatal("rules")
	}
}
