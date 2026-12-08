package triage

import "testing"

func TestSamples(t *testing.T) {
	for _, s := range Samples() {
		if d := Diagnose(s); d.Cause != s.Truth || len(d.Evidence) == 0 {
			t.Errorf("%s: got %s want %s", s.ID, d.Cause, s.Truth)
		}
	}
}

func TestDecodeErrorsWithoutLintAbstain(t *testing.T) {
	in, _ := ByID("INC-1")
	in.Lint = nil
	if d := Diagnose(in); d.Cause != CauseUnclear {
		t.Fatalf("blamed %s without a lint finding", d.Cause)
	}
}

func TestGenerateDeterministic(t *testing.T) {
	a, b := Generate(7, 6), Generate(7, 6)
	if len(a) != 24 || a[3].Cohorts[0].Sessions != b[3].Cohorts[0].Sessions {
		t.Fatal("not deterministic")
	}
}
