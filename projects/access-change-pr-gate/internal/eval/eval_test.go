package eval

import "testing"

func TestRegressionGate(t *testing.T) {
	for _, f := range Run().Failures {
		t.Error(f)
	}
}
