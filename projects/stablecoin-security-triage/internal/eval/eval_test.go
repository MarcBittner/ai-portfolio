package eval

import "testing"

func TestGate(t *testing.T) {
	rep := Run()
	on, off := rep.Rows[0], rep.Rows[1]
	if !rep.Pass || on.Precision != 1 || on.Recall != 1 || len(on.Decoys) != 0 {
		t.Fatalf("%+v", on)
	}
	if off.Gate || len(off.Decoys) != 3 || off.Precision >= 0.8 {
		t.Fatalf("verifier off must fail the gate and report the 3 decoys: %+v", off)
	}
	if on.Replayed == 0 || on.Replayed != on.ReplayOK {
		t.Fatalf("replay %d/%d", on.ReplayOK, on.Replayed)
	}
}
