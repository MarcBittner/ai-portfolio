package correlate

import (
	"testing"

	"rolloutgate/internal/sim"
)

func TestChangeAfterOnsetNeverBlamed(t *testing.T) {
	evs := []sim.Event{
		{ID: "E1", Minute: 1000, Kind: "gitops_sync", Service: "api", Scope: "all"},
		{ID: "E2", Minute: 1100, Kind: "gitops_sync", Service: "api", Scope: "all"},
	}
	r := Rank(evs, "api", 1005, false)
	if Culprit(r) != "E1" {
		t.Fatalf("%+v", r)
	}
	for _, c := range r {
		if c.ID == "E2" && c.Verdict == "blamed" {
			t.Fatal("a later change was blamed")
		}
	}
}

func TestOtherServiceAndStaleChangesNotBlamed(t *testing.T) {
	evs := []sim.Event{
		{ID: "E1", Minute: 990, Kind: "gitops_sync", Service: "web", Scope: "all"},
		{ID: "E2", Minute: 100, Kind: "gitops_sync", Service: "api", Scope: "all"},
	}
	if c := Culprit(Rank(evs, "api", 1000, false)); c != "" {
		t.Fatalf("expected no culprit, got %s", c)
	}
}

func TestLongLagConfigMergeCanBeBlamed(t *testing.T) {
	evs := []sim.Event{{ID: "E1", Minute: 100, Kind: "config_merge", Service: "api", Scope: "all"}}
	if Culprit(Rank(evs, "api", 2200, false)) != "E1" {
		t.Fatal("a config merge 35h earlier should fit")
	}
}
