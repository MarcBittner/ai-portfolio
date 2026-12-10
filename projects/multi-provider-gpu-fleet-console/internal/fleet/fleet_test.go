package fleet

import (
	"errors"
	"testing"

	"multi-provider-gpu-fleet-console/internal/authz"
)

func who(id string) authz.Person {
	p, _ := authz.Find(id)
	return p
}

var speechJob = Spec{GPU: "H100", Count: 16, Hours: 8, Dataset: "speech-corpus"}

func TestAnotherOrgCannotSeeOrTouchAnything(t *testing.T) {
	w := New()
	if _, err := w.Open(who("priya"), "quartz-serving"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("cross-org open: %v", err)
	}
	if _, err := w.SellIdle(who("priya")); err != nil {
		t.Fatal(err)
	}
	if _, err := w.Recall(who("omar"), "offer-1"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("cross-org recall: %v", err)
	}
	if err := w.Cordon(who("omar"), "page-hyperscaler-central-n3"); !errors.Is(err, ErrNotFound) {
		t.Fatalf("cross-org cordon: %v", err)
	}
	s, err := w.Snapshot(who("omar"))
	if err != nil {
		t.Fatal(err)
	}
	if len(s.Clusters) != 1 || len(s.Offers) != 0 || len(s.Calls) != 0 || len(s.Pages) != 1 {
		t.Fatalf("omar sees %d clusters, %d offers, %d calls, %d alerts", len(s.Clusters), len(s.Offers), len(s.Calls), len(s.Pages))
	}
}

func TestSpendIsHiddenWithoutTheRole(t *testing.T) {
	w := New()
	s, _ := w.Snapshot(who("lin"))
	if s.Clusters[0].WeekSpend != nil {
		t.Fatal("researcher sees spend")
	}
	s, _ = w.Snapshot(who("dana"))
	if s.Clusters[0].WeekSpend == nil || *s.Clusters[0].IdleSpend <= 0 {
		t.Fatal("finance should see spend")
	}
}

func TestSellIdleSkipsRestrictedBrokenBusyAndShortensBookedNodes(t *testing.T) {
	w := New()
	offers, err := w.SellIdle(who("priya"))
	if err != nil {
		t.Fatal(err)
	}
	got := map[string]int{}
	for _, o := range offers {
		got[o.Node] = o.Hours
	}
	if len(got) != 6 {
		t.Fatalf("offers: %v", got)
	}
	if _, ok := got["lab-onprem-n2"]; ok {
		t.Fatal("sold a node on the restricted site")
	}
	if _, ok := got["hyperscaler-central-n3"]; ok {
		t.Fatal("sold a broken node")
	}
	if got["neocloud-eu-n3"] != 29 {
		t.Fatalf("booked node offered for %d h, want 29", got["neocloud-eu-n3"])
	}
}

func TestSellThenRecallThenRun(t *testing.T) {
	w := New()
	p := who("priya")
	if _, err := w.SellIdle(p); err != nil {
		t.Fatal(err)
	}
	pl, err := w.Plan(p, speechJob)
	if err != nil {
		t.Fatal(err)
	}
	if pl.Pick != "" || len(pl.Recall) != 2 {
		t.Fatalf("want a recall of 2 nodes, got pick=%q recall=%v", pl.Pick, pl.Recall)
	}
	back, err := w.Recover(p, speechJob)
	if err != nil {
		t.Fatal(err)
	}
	if back[0].Cluster != "hyperscaler-central" {
		t.Fatalf("should recall next to the data, recalled from %s", back[0].Cluster)
	}
	j, err := w.Run(p, speechJob)
	if err != nil {
		t.Fatal(err)
	}
	if j.Cluster != "hyperscaler-central" || j.GPUs != 16 {
		t.Fatalf("job %+v", j)
	}
	if _, err := w.Run(p, speechJob); !errors.Is(err, ErrConflict) {
		t.Fatalf("second run should not fit: %v", err)
	}
}

func TestRestrictedDataStaysPut(t *testing.T) {
	pl, err := New().Plan(who("lin"), Spec{GPU: "A100", Count: 8, Hours: 4, Dataset: "clinic-audio"})
	if err != nil {
		t.Fatal(err)
	}
	if pl.Pick != "lab-onprem" {
		t.Fatalf("pick %q", pl.Pick)
	}
	for _, v := range pl.Verdicts {
		if v.Fits && v.Cluster != "lab-onprem" {
			t.Fatalf("restricted data placed on %s", v.Cluster)
		}
	}
}

func TestAlertsGroupIntoFewPagesAndCordonNeedsRole(t *testing.T) {
	w := New()
	s, _ := w.Snapshot(who("sam"))
	pages := 0
	for _, pg := range s.Pages {
		if pg.Severity == "page" {
			pages++
		}
	}
	if s.RawCount != 94 || len(s.Pages) != 3 || pages != 2 {
		t.Fatalf("raw=%d groups=%d pages=%d", s.RawCount, len(s.Pages), pages)
	}
	if err := w.Cordon(who("lin"), s.Pages[0].ID); !errors.Is(err, ErrForbidden) {
		t.Fatalf("researcher cordoned: %v", err)
	}
	if err := w.Cordon(who("sam"), s.Pages[0].ID); err != nil {
		t.Fatal(err)
	}
}

func TestBadSpecRefused(t *testing.T) {
	for _, s := range []Spec{{GPU: "H100", Count: 0, Hours: 1}, {GPU: "TPU", Count: 8, Hours: 1}, {GPU: "H100", Count: 8, Hours: 9999}} {
		if _, err := New().Plan(who("priya"), s); err == nil {
			t.Errorf("accepted %+v", s)
		}
	}
}

func TestOnlyTheHungJobLooksStalled(t *testing.T) {
	s, _ := New().Snapshot(who("priya"))
	var stalled []string
	for _, c := range s.Clusters {
		for _, n := range c.Nodes {
			if n.State == "stalled" {
				stalled = append(stalled, n.Name)
			}
		}
	}
	if len(stalled) != 1 || stalled[0] != "marketplace-east-n4" {
		t.Fatalf("stalled: %v", stalled)
	}
}
