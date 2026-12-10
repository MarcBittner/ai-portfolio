package eval

import "testing"

func TestEvalPasses(t *testing.T) {
	r := Run()
	if !r.Passed {
		t.Fatal(r.Failures)
	}
}
