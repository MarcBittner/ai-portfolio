package fleet

import (
	"errors"
	"testing"

	"envlife/internal/llm"
)

const good = "Dedicated in our own AWS account in us-east-1. 4,000 requests per second."

func TestProvisionNeedsApproverReadyPlanAndMatchingHash(t *testing.T) {
	e := New(good)
	if !errors.Is(e.Provision(" ", e.Plan.Hash), ErrApprover) || !errors.Is(e.Provision("a", "beef"), ErrStale) {
		t.Fatal("approval not enforced")
	}
	b := New("BYOC on GCP in us-central1, EU data, 900 rps.")
	if !errors.Is(b.Provision("a", b.Plan.Hash), ErrBlocked) {
		t.Fatal("blocked plan applied")
	}
	if len(e.Audit) != 0 || len(b.Audit) != 0 {
		t.Fatal("refused calls must not write audit entries")
	}
	if err := e.Provision("a", e.Plan.Hash); err != nil || e.Status != Live {
		t.Fatal(err, e.Status)
	}
}

func TestFailedUpgradeRollsBackNodesThenRetrySucceeds(t *testing.T) {
	e := New(good)
	if !errors.Is(e.Upgrade("a", false), ErrState) {
		t.Fatal("upgrade before provision")
	}
	_ = e.Provision("a", e.Plan.Hash)
	if err := e.Upgrade("a", true); err != nil {
		t.Fatal(err)
	}
	if e.Status != RolledBack || e.NodePool != "1.30" || e.ControlPlane != "1.31" || e.Incident == nil {
		t.Fatalf("%+v", e)
	}
	facts, fallback, ok := e.Facts("rca")
	if !ok || llm.Validate(fallback, facts) != nil {
		t.Fatal("template must pass its own number check", llm.Validate(fallback, facts))
	}
	if err := e.Upgrade("a", false); err != nil || e.NodePool != "1.31" || e.ControlPlane != "1.31" || e.Incident != nil {
		t.Fatalf("%v %+v", err, e)
	}
}

func TestDecommissionNeedsTheWordAndReversesOrder(t *testing.T) {
	e := New(good)
	_ = e.Provision("a", e.Plan.Hash)
	if e.Decommission("a", "yes") == nil || e.Status != Live {
		t.Fatal("confirmation not enforced")
	}
	if err := e.Decommission("a", "decommission"); err != nil {
		t.Fatal(err)
	}
	if last := e.Audit[len(e.Audit)-1]; last.Note != e.Plan.Modules[0].Name {
		t.Fatalf("first module must be destroyed last, got %s", last.Note)
	}
}

func TestSharedTenantHasNoClusterUpgrade(t *testing.T) {
	e := New("Multi-tenant on AWS in us-east-1, 90 rps.")
	_ = e.Provision("a", e.Plan.Hash)
	if !errors.Is(e.Upgrade("a", false), ErrState) {
		t.Fatal("tenants do not upgrade the shared cluster")
	}
}
