package ship

import (
	"strings"
	"testing"

	"workbench/internal/engine"
)

func start(t *testing.T, scenario string) *Entry {
	t.Helper()
	e, err := NewStore().Start("checkout-api", scenario)
	if err != nil {
		t.Fatal(err)
	}
	return e
}

func zone(e *Entry, name string) string {
	for _, z := range ZoneStates(e.Run.History) {
		if z.Name == name {
			return z.State
		}
	}
	return ""
}

func TestCleanReleaseWaitsForApprovalThenShipsEveryZone(t *testing.T) {
	e := start(t, "clean")
	if e.Run.Status != engine.Waiting || e.Run.Waiting != "approve-promotion" {
		t.Fatalf("status %s waiting %q", e.Run.Status, e.Run.Waiting)
	}
	if zone(e, "zone-a") != "healthy" || zone(e, "zone-b") != "pending" {
		t.Fatalf("only the canary should be live: %v", ZoneStates(e.Run.History))
	}
	e.Run.Signal("approve-promotion", "approve")
	e.Run.Advance("v1", V1)
	if e.Run.Status != engine.Completed || !strings.HasPrefix(e.Run.Result, "released") {
		t.Fatalf("status %s result %q", e.Run.Status, e.Run.Result)
	}
	for _, z := range Zones {
		if zone(e, z) != "healthy" {
			t.Errorf("%s is %s", z, zone(e, z))
		}
	}
}

func TestOnlyTheLostShardIsRetried(t *testing.T) {
	e := start(t, "flaky-shard")
	if e.Run.Executed["test-shard-3"] != 2 || e.Run.Executed["test-shard-2"] != 1 {
		t.Fatalf("executions: %v", e.Run.Executed)
	}
}

func TestBadCanaryRollsBackAndNeverPromotes(t *testing.T) {
	e := start(t, "bad-canary")
	if e.Run.Status != engine.Completed || !strings.HasPrefix(e.Run.Result, "rolled-back") {
		t.Fatalf("status %s result %q", e.Run.Status, e.Run.Result)
	}
	if zone(e, "zone-a") != "rolled back" || e.Run.Executed["deploy-zone-b"] != 0 {
		t.Fatalf("zones %v, deploy-zone-b ran %d", ZoneStates(e.Run.History), e.Run.Executed["deploy-zone-b"])
	}
}

func TestLateGateRollsBackInReverseOrder(t *testing.T) {
	e := start(t, "late-gate")
	e.Run.Signal("approve-promotion", "approve")
	e.Run.Advance("v1", V1)
	var order []string
	for _, ev := range e.Run.History {
		if ev.Kind == engine.EvDone && strings.HasPrefix(ev.Name, "rollback-") {
			order = append(order, ev.Name)
		}
	}
	if strings.Join(order, ",") != "rollback-zone-c,rollback-zone-b,rollback-zone-a" {
		t.Fatalf("rollback order %v", order)
	}
}

func TestRejectedPromotionRollsBackTheCanary(t *testing.T) {
	e := start(t, "clean")
	e.Run.Signal("approve-promotion", "reject")
	e.Run.Advance("v1", V1)
	if zone(e, "zone-a") != "rolled back" || e.Run.Executed["deploy-zone-b"] != 0 {
		t.Fatalf("zones %v", ZoneStates(e.Run.History))
	}
}

func TestCrashAfterCanaryResumesWithoutDeployingTwice(t *testing.T) {
	e := start(t, "worker-crash")
	if e.Run.Status != engine.WorkerDown {
		t.Fatalf("status %s", e.Run.Status)
	}
	e.Run.Advance("v1", V1)
	if e.Run.Executed["deploy-zone-a"] != 1 {
		t.Fatalf("canary deployed %d times", e.Run.Executed["deploy-zone-a"])
	}
	if e.Run.Status != engine.Waiting {
		t.Fatalf("new worker should reach the approval gate, got %s", e.Run.Status)
	}
	if r := e.Run.Replays[1]; r.Replayed < 6 || r.Executed == 0 {
		t.Fatalf("replay %+v", r)
	}
}

func TestShippingReorderedCodeMidFlightFailsLoudly(t *testing.T) {
	e := start(t, "clean")
	before := e.Run.Executed["image-scan"]
	e.Run.Advance("v2", V2)
	if e.Run.Status != engine.Failed || !strings.Contains(e.Run.Error, "image-scan") {
		t.Fatalf("status %s err %q", e.Run.Status, e.Run.Error)
	}
	if e.Run.Executed["image-scan"] != before {
		t.Fatal("the incompatible worker ran an activity")
	}
}

func TestUnknownScenarioIsRejected(t *testing.T) {
	if _, err := NewStore().Start("x", "nope"); err == nil {
		t.Fatal("expected an error")
	}
}
