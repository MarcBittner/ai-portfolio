package eval

import "testing"

func TestAllLabelledCases(t *testing.T) {
	if r := Run(); !r.Pass {
		t.Fatal(r.Misses)
	}
}

func TestGateCanFail(t *testing.T) {
	old := Cases[0].Region
	Cases[0].Region = "eu-west-1"
	defer func() { Cases[0].Region = old }()
	if Run().Pass {
		t.Fatal("a wrong answer key must fail the gate")
	}
}
