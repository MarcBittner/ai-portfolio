package sample_test

import (
	"bytes"
	"fmt"
	"testing"

	"remote-build-slowdown-triage/internal/execlog"
	"remote-build-slowdown-triage/internal/sample"
	"remote-build-slowdown-triage/internal/triage"
)

// The incident is planted: a changed PATH, a short pool, one slow host, a lost tool binary
// and one honest proto edit. The analysis has to find exactly those.
func TestFindsThePlantedCauses(t *testing.T) {
	base, err := execlog.Parse(bytes.NewReader(sample.Baseline()))
	if err != nil {
		t.Fatal(err)
	}
	slow, err := execlog.Parse(bytes.NewReader(sample.Slow()))
	if err != nil {
		t.Fatal(err)
	}
	r, err := triage.Analyze(base, slow)
	if err != nil {
		t.Fatal(err)
	}
	found := map[string]triage.Factor{}
	sum := 0.0
	for _, f := range r.Factors {
		found[f.ID] = f
		sum += f.Seconds
		t.Logf("%-10s %6.0fs alone %6.0fs actions %d onPath %d | %s", f.ID, f.Seconds, f.Alone, f.Actions, f.OnPath, f.Evidence[0].Detail)
	}
	t.Log(r.Headline, fmt.Sprintf("base %.0f slow %.0f residual %.1f %s", r.Base.Observed, r.Slow.Observed, r.Residual, r.Confidence), r.Warnings)
	t.Log(r.Reply)
	for _, id := range []string{"queue", "cachelost", "workers", "env", "source"} {
		if _, ok := found[id]; !ok {
			t.Errorf("missed %s", id)
		}
	}
	if len(found) != 5 {
		t.Errorf("want five causes, got %d", len(found))
	}
	if got := r.ReplayAll - r.ReplayNone - sum; got > 0.01 || got < -0.01 {
		t.Errorf("shares do not add up: %.3f", got)
	}
	if r.Confidence != "high" || r.Verdict != "both" && r.Verdict != "ours" {
		t.Errorf("%s %s", r.Verdict, r.Confidence)
	}
	if !bytes.Equal(sample.Slow(), sample.Slow()) {
		t.Error("sample is not the same each time")
	}
}

// The figures the README quotes for the guided path.
func TestTheGuidedPathShowsTheQuotedTimes(t *testing.T) {
	base, _ := execlog.Parse(bytes.NewReader(sample.Baseline()))
	slow, _ := execlog.Parse(bytes.NewReader(sample.Slow()))
	r, err := triage.Analyze(base, slow)
	if err != nil {
		t.Fatal(err)
	}
	env, queue, alone := 0, 0, 0.0
	for i, f := range r.Factors {
		if f.ID == "env" {
			env, alone = 1<<i, alone+f.Alone
		}
		if f.ID == "queue" {
			queue, alone = 1<<i, alone+f.Alone
		}
	}
	top := len(r.Subsets) - 1
	saved := func(off int) float64 { return r.Subsets[top] - r.Subsets[top&^off] }
	for want, got := range map[string]float64{
		"2m 30s": r.Base.Observed, "14m 06s": r.Slow.Observed,
		"7m 14s": r.Slow.Observed - saved(env), "6m 29s": r.Slow.Observed - saved(env|queue),
		"7m 37s": saved(env | queue), "10m 47s": alone,
	} {
		if triage.Span(got) != want {
			t.Errorf("README says %s, the replay gives %s", want, triage.Span(got))
		}
	}
}
