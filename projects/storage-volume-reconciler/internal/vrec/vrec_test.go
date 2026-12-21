package vrec

import (
	"errors"
	"testing"
)

func TestEvalScenario(t *testing.T) {
	for _, c := range Eval() {
		if !c.OK {
			t.Errorf("%s: %s", c.Name, c.Note)
		}
	}
}

func TestPlanRejectsBadClaims(t *testing.T) {
	c := NewCluster()
	d := c.Desired()
	d.Claims[2].QoSMBps = 500 // dataset-images sits on the NAS, which has no QoS
	d.Claims[4].Clients = []string{"a", "b"}
	d.Claims = append(d.Claims, Claim{Name: "ckpt-train-a", Class: "flash", SizeGiB: 1, Access: "RWX", Clients: []string{"x"}}, Claim{Name: "x", Class: "nope", SizeGiB: 1, Access: "RWX", Clients: []string{"x"}})
	c.SetDesired(d)
	if got := len(c.Plan().Errors); got != 4 {
		t.Fatalf("want 4 validation errors, got %d: %v", got, c.Plan().Errors)
	}
}

func TestShrinkIsRefusedNotApplied(t *testing.T) {
	c := NewCluster()
	c.Apply(false)
	d := c.Desired()
	d.Claims[0].SizeGiB = 100
	c.SetDesired(d)
	res, _ := c.Apply(false)
	if len(res) != 1 || res[0].Status != "refused" {
		t.Fatalf("got %+v", res)
	}
	if v, _ := c.drivers["flash-1"].Get("ckpt-train-a"); v.SizeGiB != 512 {
		t.Fatalf("volume shrank to %d", v.SizeGiB)
	}
}

func TestCapacityIsEnforced(t *testing.T) {
	c := NewCluster()
	d := c.Desired()
	d.Claims[2].SizeGiB = 3500
	c.SetDesired(d)
	res, _ := c.Apply(false)
	failed := 0
	for _, r := range res {
		if r.Status == "failed" {
			failed++
		}
	}
	if failed != 1 {
		t.Fatalf("want the second NAS claim to fail: 3500 + 1000 GiB on a 4096 GiB NAS, got %d failures", failed)
	}
}

func TestCreateIsIdempotentAndConflictsOnSize(t *testing.T) {
	s := NewSim("x", FlashNFS, 100, 100)
	v := Volume{Name: "a", SizeGiB: 10, ExportClients: []string{"c"}}
	if err := s.Create(v); err != nil {
		t.Fatal(err)
	}
	if err := s.Create(v); err != nil {
		t.Fatalf("repeat create: %v", err)
	}
	v.SizeGiB = 20
	if err := s.Create(v); !errors.Is(err, ErrConflict) {
		t.Fatalf("want conflict, got %v", err)
	}
}

func TestSaturationNeedsTheOverlap(t *testing.T) {
	c := NewCluster()
	c.Apply(false)
	if f := c.Diagnose(); len(f) != 1 || f[0].Subject != "flash-1" {
		t.Fatalf("seeded cluster should flag only flash-1: %+v", f)
	}
	for _, b := range c.Telemetry().Backends {
		if b.Backend == "nas-1" && b.UtilP95 >= SaturationUtil {
			t.Fatalf("NAS should be healthy, util %v", b.UtilP95)
		}
	}
}
