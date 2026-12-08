package engine

import (
	"strings"
	"testing"
	"time"
)

func fast() Config {
	return Config{StepDelay: time.Millisecond, DetectDelay: 20 * time.Millisecond,
		SLOLatency: 5 * time.Second, SLOTarget: 0.95}
}

func run(t *testing.T, mode Mode, preset bool) Snapshot {
	t.Helper()
	f := NewFleet("t", mode, fast())
	f.Start(preset)
	f.Wait()
	return f.Snapshot()
}

func TestDurableNoFault(t *testing.T) {
	s := run(t, Durable, false).Summary
	if s.Completed != 6 || s.Failed != 0 || s.DuplicateResources != 0 || s.LeakedResources != 0 {
		t.Fatalf("%+v", s)
	}
	if s.Resources != 24 || s.SLO.BurnRate != 0 {
		t.Fatalf("%+v", s)
	}
}

func TestDurableSurvivesPodKillWithoutDuplicates(t *testing.T) {
	snap := run(t, Durable, true)
	s := snap.Summary
	if s.Completed != 6 || s.Failed != 0 {
		t.Fatalf("%+v", s)
	}
	if s.DuplicateResources != 0 || s.LeakedResources != 0 || s.Resources != 24 {
		t.Fatalf("duplicates or leaks: %+v", s)
	}
	if s.DedupedCalls != 1 {
		t.Fatalf("the re-executed load balancer call must be deduplicated once: %+v", s)
	}
	if s.ReplayedSteps != 3 || s.Resumed != 2 || s.PodsKilled != 1 || s.MTTRMS <= 0 {
		t.Fatalf("%+v", s)
	}
	var sawReplacement bool
	for _, p := range snap.Pods {
		if p.Name == "pod-2b" && p.State == "running" {
			sawReplacement = true
		}
	}
	if !sawReplacement {
		t.Fatalf("pods: %+v", snap.Pods)
	}
}

func TestNaiveRetryLeaksAndFails(t *testing.T) {
	snap := run(t, Naive, true)
	s := snap.Summary
	if s.Completed != 5 || s.Failed != 1 {
		t.Fatalf("%+v", s)
	}
	if s.DuplicateResources != 1 || s.LeakedResources != 4 || s.LeakedMonthlyUSD != 32.6 {
		t.Fatalf("%+v", s)
	}
	if s.SLO.BurnRate <= 1 {
		t.Fatalf("a failed workflow must burn the budget: %+v", s.SLO)
	}
	var failed string
	for _, w := range snap.Workflows {
		if w.State == Failed {
			failed = w.Error
		}
	}
	if !strings.Contains(failed, "AlreadyExists") {
		t.Fatalf("failed: %q", failed)
	}
}

func TestManualKillAnyWorkflow(t *testing.T) {
	f := NewFleet("t", Durable, Config{StepDelay: 5 * time.Millisecond, DetectDelay: 20 * time.Millisecond,
		SLOLatency: 5 * time.Second, SLOTarget: 0.95})
	f.Start(false)
	if !f.Arm(Fault{Pod: "pod-0", Step: -1}) {
		t.Fatal("arm refused")
	}
	f.Wait()
	s := f.Snapshot().Summary
	if s.PodsKilled != 1 || s.Completed != 6 || s.DuplicateResources != 0 {
		t.Fatalf("%+v", s)
	}
}

func TestArmRejectsUnknownPod(t *testing.T) {
	f := NewFleet("t", Durable, fast())
	f.Start(false)
	if f.Arm(Fault{Pod: "pod-9", Step: -1}) {
		t.Fatal("unknown pod armed")
	}
	f.Wait()
}

func TestSLOBurnMath(t *testing.T) {
	f := NewFleet("t", Durable, fast())
	f.wfs = make([]*Workflow, 20)
	o := f.sloLocked([]int64{10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 10, 6000})
	if o.Good != 18 || o.BurnRate != 2 || o.BudgetUsedPct != 200 {
		t.Fatalf("%+v", o)
	}
}
