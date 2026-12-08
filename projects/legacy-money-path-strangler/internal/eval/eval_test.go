package eval

import "testing"

func TestEvalPasses(t *testing.T) {
	r := Run()
	if !r.Pass || r.ReplayCorrect != 13 || r.ReviewCorrect != 3 || r.GuardRejected != 3 || r.GuardCases != 3 {
		t.Errorf("%+v", r)
	}
}
