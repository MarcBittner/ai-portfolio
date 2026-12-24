package api

import (
	"testing"

	"console/internal/flow"
)

func TestSummaryPutsOnCallFirst(t *testing.T) {
	st := flow.State{Status: "running", Steps: []flow.StepState{{Status: "needs-approval"}, {Status: "failed"}}}
	if got := needs(st, true); got != "failed: needs on-call" {
		t.Fatal(got)
	}
	if got := needs(st, false); got != "stalled: no worker" {
		t.Fatal(got)
	}
}
