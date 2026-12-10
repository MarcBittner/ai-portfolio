package stack

import (
	"encoding/json"
	"testing"
)

func TestEval(t *testing.T) {
	for _, r := range Eval().Rows {
		if !r.Pass {
			t.Errorf("%s: want %q got %q", r.Case, r.Want, r.Got)
		}
	}
}

func TestFreshSampleFailsEveryCheckAndFixesAll(t *testing.T) {
	a := Samples[0].Account
	if n := len(Failed(Policy(a))); n != 7 {
		t.Fatalf("want 7 failures, got %d", n)
	}
	if left := Failed(Policy(Remediate(a))); len(left) != 0 {
		t.Fatalf("left after fixes: %v", left)
	}
	if len(Failed(Policy(a))) != 7 {
		t.Fatal("Remediate changed its input")
	}
}

func TestInstallGate(t *testing.T) {
	bad, good := Samples[0].Account, Samples[1].Account
	if _, err := Install(bad, "sam", Hash(bad)); err == nil {
		t.Error("installed into a failing account")
	}
	if _, err := Install(good, "  ", Hash(good)); err == nil {
		t.Error("installed without an approver")
	}
	if _, err := Install(good, "sam", Hash(bad)); err == nil {
		t.Error("installed a plan that was not reviewed")
	}
	c, err := Install(good, "sam", Hash(good))
	if err != nil || c.Health().Verdict != "healthy" {
		t.Fatalf("install: %v", err)
	}
}

func TestGPULossDegradesAModel(t *testing.T) {
	a := Remediate(Samples[0].Account)
	c, err := Install(a, "sam", Hash(a))
	if err != nil {
		t.Fatal(err)
	}
	if err := c.Inject("gpu-node-lost"); err != nil {
		t.Fatal(err)
	}
	if h := c.Health(); len(h.Problems) < 2 || h.GPUs != a.GPUQuota-4 {
		t.Fatalf("health: %+v", h)
	}
	if c.Inject("mesh-drift") == nil {
		t.Error("second fault accepted before reconcile")
	}
	c.Reconcile()
	if c.Health().Verdict != "healthy" {
		t.Error("did not recover")
	}
}

func TestParse(t *testing.T) {
	b, _ := json.Marshal(Samples[0].Account)
	if _, err := Parse(b); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{`{}`, `nope`, `{"customer":"x","region":"r","cloud":"aws","extra":1}`,
		`{"customer":"x","region":"r","cloud":"aws","models":[{"name":"A B","gpus_per_replica":1,"replicas":1}]}`} {
		if _, err := Parse([]byte(bad)); err == nil {
			t.Errorf("accepted %s", bad)
		}
	}
}
