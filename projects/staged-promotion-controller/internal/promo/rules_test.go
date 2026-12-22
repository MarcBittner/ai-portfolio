package promo

import (
	"errors"
	"testing"
	"time"
)

func fleet(version string) []Cluster {
	var f []Cluster
	for _, c := range seedFleet {
		f = append(f, Cluster{Name: c.name, Region: c.region, Stage: c.stage, Wave: c.wave, Desired: version, Live: version, Phase: PhaseHealthy})
	}
	return f
}

func TestStagesCannotBeSkipped(t *testing.T) {
	f := fleet(BaseVersion)
	if err := CanPromote("v2.4.1", "prod", f, nil); !errors.Is(err, ErrRefused) {
		t.Fatalf("prod before staging: %v", err)
	}
	if err := CanPromote("v2.4.1", "dev", f, nil); err != nil {
		t.Fatal(err)
	}
	if err := CanPromote("v2.4.1", "dev", f, []Promotion{{Stage: "dev", Status: StatusHalted}}); !errors.Is(err, ErrRefused) {
		t.Fatalf("second open promotion: %v", err)
	}
}

func TestRequesterCannotApprove(t *testing.T) {
	p := Promotion{Status: StatusAwaiting, RequestedBy: "release-engineer"}
	if err := CanApprove(p, "release-engineer"); !errors.Is(err, ErrRefused) {
		t.Fatalf("self approval: %v", err)
	}
	if err := CanApprove(p, "on-call-lead"); err != nil {
		t.Fatal(err)
	}
}

func TestPlanRollsOneWaveWithBoundedParallelism(t *testing.T) {
	step := Plan(Promotion{Version: "v2.4.1", Stage: "prod"}, fleet(BaseVersion), nil)
	if len(step.Apply) != MaxParallel || step.Apply[0] != "prod-apse1-a" || step.Apply[1] != "prod-apse1-b" {
		t.Fatalf("apply = %v", step.Apply)
	}
}

func TestPlanStopsOnFailureAndFreeze(t *testing.T) {
	f := fleet(BaseVersion)
	f[3].Desired, f[3].Phase = "v2.4.0", PhaseDegraded
	if step := Plan(Promotion{Version: "v2.4.0", Stage: "prod"}, f, nil); step.Status != StatusHalted || len(step.Apply) != 0 {
		t.Fatalf("degraded: %+v", step)
	}
	step := Plan(Promotion{Version: "v2.4.1", Stage: "prod"}, fleet(BaseVersion), map[string]bool{"ap-southeast-1": true})
	if step.Status != StatusFrozen || len(step.Apply) != 0 {
		t.Fatalf("frozen: %+v", step)
	}
}

func TestChainDetectsAnEditedEntry(t *testing.T) {
	var chain []Entry
	prev := ""
	for i := int64(1); i <= 3; i++ {
		e := Entry{Seq: i, At: time.Unix(i, 0), Actor: "a", Action: "b", Prev: prev}
		e.Hash = e.digest()
		prev = e.Hash
		chain = append(chain, e)
	}
	if got := VerifyChain(chain); got != 0 {
		t.Fatalf("intact chain reported broken at %d", got)
	}
	chain[1].Actor = "someone-else"
	if got := VerifyChain(chain); got != 2 {
		t.Fatalf("broken at %d, want 2", got)
	}
}
