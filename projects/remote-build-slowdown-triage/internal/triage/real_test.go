package triage_test

import (
	"os"
	"testing"

	"remote-build-slowdown-triage/internal/execlog"
	"remote-build-slowdown-triage/internal/triage"
)

func read(t *testing.T, name string) []*execlog.Spawn {
	t.Helper()
	f, err := os.Open("../../testdata/" + name)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	s, err := execlog.Parse(f)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

// Both logs come from Bazel 7. The baseline is all disk cache hits, whose startTime is the
// time of the run that first built them, seconds before this one. Read naively the baseline
// looks 8 s long; it took under a second.
func TestLogsWrittenByBazel(t *testing.T) {
	r, err := triage.Analyze(read(t, "real-baseline-bazel7.json"), read(t, "real-env-change-bazel7.json"))
	if err != nil {
		t.Fatal(err)
	}
	if r.Base.Observed > 1 {
		t.Errorf("baseline read as %.1f s: cache hit start times were believed", r.Base.Observed)
	}
	if len(r.Factors) != 1 || r.Factors[0].ID != "env" || r.Factors[0].Actions != 6 {
		t.Fatalf("want the variable change on six actions, got %+v", r.Factors)
	}
	if r.Verdict != "theirs" || r.Confidence != "high" {
		t.Errorf("%s %s residual %.2f", r.Verdict, r.Confidence, r.Residual)
	}
}
