package eval

import "testing"

func TestGate(t *testing.T) {
	r := Run()
	if !r.Pass {
		t.Fatalf("%v\n%+v", r.Gate, r)
	}
	if r.CleanBuilds < 40 || len(r.Lint) != 8 {
		t.Fatalf("eval too small: %+v", r)
	}
}
