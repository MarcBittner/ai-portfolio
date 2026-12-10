package eval

import "testing"

func TestGate(t *testing.T) {
	if r := Run(); !r.Passed {
		t.Fatal(r.Failures)
	}
}
