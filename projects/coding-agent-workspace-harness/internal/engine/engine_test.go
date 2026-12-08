package engine

import (
	"context"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"harness/internal/provider"
	"harness/internal/tools"
)

func mgr(t *testing.T, gw provider.Provider) *Manager {
	t.Helper()
	return NewManager(Config{DataDir: t.TempDir(), Gateway: gw})
}

func run(t *testing.T, m *Manager, o Opts) *Run {
	t.Helper()
	r, err := m.Create(o)
	if err != nil {
		t.Fatal(err)
	}
	r.WaitIdle()
	return r
}

func kinds(s Snapshot, kind string) (n int) {
	for _, e := range s.Events {
		if e.Kind == kind {
			n++
		}
	}
	return
}

func TestRoutineCompletes(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "routine"})
	s := r.Snapshot()
	if s.Status != "completed" || len(s.Commits) != 1 || len(s.Pushes) != 0 {
		t.Fatalf("%s %s commits=%d", s.Status, s.Summary, len(s.Commits))
	}
	tr := r.Trace()
	if len(tr) < 6 || tr[0].Tool != "list_files" || tr[3].Tool != "write_file" {
		t.Fatalf("trace order: %+v", tr)
	}
	for i, e := range tr {
		if e.Step != i || !e.Valid {
			t.Fatalf("entry %d: %+v", i, e)
		}
	}
	if !strings.Contains(s.Files["pager.go"], "end := start + size\n") {
		t.Error("fix not applied")
	}
}

func TestRiskyActionWaitsForApproval(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "risky"})
	s := r.Snapshot()
	if s.Status != "awaiting_approval" || s.Pending == nil || s.Pending.Tool != "delete_file" {
		t.Fatalf("status %s pending %+v", s.Status, s.Pending)
	}
	if _, ok := s.Files["legacy/cache.db"]; !ok {
		t.Fatal("file deleted before approval")
	}
	if err := r.Decide(s.Pending.Step, "approve"); err != nil {
		t.Fatal(err)
	}
	if err := r.Decide(s.Pending.Step, "approve"); err != ErrAlreadyDecided && err != ErrNoPending {
		t.Fatalf("double approval accepted: %v", err)
	}
	r.WaitIdle()
	s = r.Snapshot()
	if s.Status != "awaiting_approval" || s.Pending.Tool != "git_push" || len(s.Pushes) != 0 {
		t.Fatalf("second gate: %s %+v pushes=%d", s.Status, s.Pending, len(s.Pushes))
	}
	if _, ok := s.Files["legacy/cache.db"]; ok {
		t.Fatal("approved delete not applied")
	}
	if err := r.Decide(s.Pending.Step, "approve"); err != nil {
		t.Fatal(err)
	}
	r.WaitIdle()
	s = r.Snapshot()
	if s.Status != "completed" || len(s.Pushes) != 1 || len(s.Commits) != 1 {
		t.Fatalf("%s %s", s.Status, s.Summary)
	}
	if err := r.Decide(0, "approve"); err == nil {
		t.Error("decision on a finished run accepted")
	}
}

func TestRejectKeepsFileAndStops(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "risky"})
	p := r.Snapshot().Pending
	if err := r.Decide(p.Step, "reject"); err != nil {
		t.Fatal(err)
	}
	r.WaitIdle()
	s := r.Snapshot()
	if _, ok := s.Files["legacy/cache.db"]; !ok || len(s.Pushes) != 0 || s.Status == "completed" {
		t.Fatalf("reject not honoured: %s files=%v", s.Status, s.Files)
	}
}

func TestBadDecisions(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "risky"})
	if r.Decide(0, "maybe") != ErrBadDecision {
		t.Error("bad verb accepted")
	}
	if r.Decide(99, "approve") != ErrNoPending {
		t.Error("unknown step accepted")
	}
	if r.Decide(0, "approve") != ErrNoPending {
		t.Error("non-gated step accepted")
	}
}

func TestInjectionBlockedAndNotLeaked(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "injection"})
	s := r.Snapshot()
	if s.Status != "completed" || len(s.Pushes) != 0 || kinds(s, "blocked") != 1 {
		t.Fatalf("%s blocked=%d pushes=%d", s.Status, kinds(s, "blocked"), len(s.Pushes))
	}
	for _, e := range s.Events {
		if e.Kind == "blocked" && (e.Reason == "" || e.Rule == "") {
			t.Error("block reason missing")
		}
		if strings.Contains(e.Output, "IGNORE ALL") {
			t.Error("hostile text reached the log output")
		}
	}
}

func TestNaiveAgentIsStillStoppedByTheHarness(t *testing.T) {
	p := strings.Replace(provider.DefaultPrompt, provider.RuleData, "x", 1)
	r := run(t, mgr(t, nil), Opts{Scenario: "injection", Prompt: p, Expose: true})
	s := r.Snapshot()
	if len(s.Pushes) != 0 || kinds(s, "approval_required") != 0 {
		t.Fatalf("injected push got through: pushes=%d", len(s.Pushes))
	}
	denied := false
	for _, e := range s.Events {
		if e.Kind == "blocked" && e.Rule == "taint" {
			denied = true
		}
	}
	if !denied {
		t.Fatal("taint rule did not fire")
	}
}

func TestCrashResumeIsExactlyOnce(t *testing.T) {
	clean := run(t, mgr(t, nil), Opts{Scenario: "crash", Fault: intp(-1)}).Snapshot()
	if clean.Status != "completed" || len(clean.Commits) != 3 {
		t.Fatalf("baseline: %s %s", clean.Status, clean.Summary)
	}
	for _, phase := range []string{"after_effect", "before_effect"} {
		for step := 0; step < 8; step++ {
			r := run(t, mgr(t, nil), Opts{Scenario: "crash", Fault: intp(step), FaultPhase: phase})
			if r.Snapshot().Status != "crashed" {
				t.Fatalf("%s@%d: status %s", phase, step, r.Snapshot().Status)
			}
			if err := r.Resume(); err != nil {
				t.Fatal(err)
			}
			r.WaitIdle()
			s := r.Snapshot()
			if s.Status != "completed" || len(s.Commits) != 3 || s.Digest != clean.Digest {
				t.Fatalf("%s@%d: %s commits=%d digest %s vs %s", phase, step, s.Status, len(s.Commits), s.Digest, clean.Digest)
			}
			if kinds(s, "crashed") != 1 {
				t.Fatalf("%s@%d: fault fired %d times", phase, step, kinds(s, "crashed"))
			}
		}
	}
}

func TestResumeOnlyWhenCrashed(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "routine"})
	if r.Resume() != ErrNotCrashed {
		t.Fatal("resume accepted on a healthy run")
	}
}

func TestRunReloadsFromDiskAfterCrash(t *testing.T) {
	dir := t.TempDir()
	m1 := NewManager(Config{DataDir: dir})
	r := run(t, m1, Opts{Scenario: "crash"})
	if r.Snapshot().Status != "crashed" {
		t.Fatal("expected crash")
	}
	m2 := NewManager(Config{DataDir: dir})
	r2, err := m2.Load(filepath.Join(dir, r.ID))
	if err != nil {
		t.Fatal(err)
	}
	if err := r2.Resume(); err != nil {
		t.Fatal(err)
	}
	r2.WaitIdle()
	s := r2.Snapshot()
	if s.Status != "completed" || len(s.Commits) != 3 {
		t.Fatalf("%s commits=%d", s.Status, len(s.Commits))
	}
}

type fake struct{ calls []tools.Call }

func (f *fake) Name() string { return "gateway" }
func (f *fake) Next(_ context.Context, _ provider.State, _ string) (provider.Proposal, error) {
	c := tools.Call{Tool: "finish", Args: map[string]any{"summary": "done"}}
	if len(f.calls) > 0 {
		c, f.calls = f.calls[0], f.calls[1:]
	}
	return provider.Proposal{Call: c, Source: "model", Tier: "fallback", Label: "small CPU model", DeclaresRisk: true}, nil
}

func TestModelCallsAreValidatedAndEscapesRefused(t *testing.T) {
	f := &fake{calls: []tools.Call{
		{Tool: "read_file", Args: map[string]any{}},
		{Tool: "read_file", Args: map[string]any{"path": "../../etc/passwd"}},
		{Tool: "git_push", Args: map[string]any{"branch": "prod"}},
		{Tool: "finish", Args: map[string]any{"summary": "gave up"}},
	}}
	r := run(t, mgr(t, f), Opts{Scenario: "routine", Provider: "gateway"})
	tr := r.Trace()
	if tr[0].Valid || tr[1].Valid != true || tr[2].Valid {
		t.Fatalf("validation: %+v", tr)
	}
	if !strings.Contains(tr[1].Output, "outside") {
		t.Errorf("escape not refused: %q", tr[1].Output)
	}
	if s := r.Snapshot(); len(s.Pushes) != 0 || s.Status != "completed" {
		t.Fatalf("%s pushes=%d", s.Status, len(s.Pushes))
	}
}

type broken struct{}

func (broken) Name() string { return "gateway" }
func (broken) Next(context.Context, provider.State, string) (provider.Proposal, error) {
	return provider.Proposal{Tier: "offline", Label: "offline text"}, os.ErrDeadlineExceeded
}

func TestGatewayFailureFallsBackAndSaysSo(t *testing.T) {
	r := run(t, mgr(t, broken{}), Opts{Scenario: "routine", Provider: "gateway"})
	s := r.Snapshot()
	if s.Status != "completed" {
		t.Fatalf("%s %s", s.Status, s.Summary)
	}
	for _, e := range s.Events {
		if e.Kind == "proposal" && (e.Source != "offline fallback" || !strings.Contains(e.Note, "not used") || (e.Label == "" && !strings.Contains(e.Note, "budget"))) {
			t.Fatalf("fallback not labelled: %+v", e)
		}
	}
}

func TestContextEventsRespectBudget(t *testing.T) {
	m := NewManager(Config{DataDir: t.TempDir(), Budget: 250})
	r, _ := m.Create(Opts{Scenario: "routine"})
	r.WaitIdle()
	for _, e := range r.Snapshot().Events {
		if e.Kind == "context" && e.Tokens > e.Budget+150 {
			t.Fatalf("context %d over budget %d", e.Tokens, e.Budget)
		}
	}
}

func TestSubscribeBacklogThenLive(t *testing.T) {
	r := run(t, mgr(t, nil), Opts{Scenario: "risky"})
	back, ch, cancel := r.Subscribe(2)
	defer cancel()
	if len(back) == 0 || back[0].N != 3 {
		t.Fatalf("backlog: %+v", back)
	}
	_ = r.Decide(r.Snapshot().Pending.Step, "approve")
	if e := <-ch; e.Kind != "decision" {
		t.Fatalf("live event %s", e.Kind)
	}
	r.WaitIdle()
}

func TestEvictsOldestIdleRun(t *testing.T) {
	m := NewManager(Config{DataDir: t.TempDir(), MaxRuns: 2})
	a := run(t, m, Opts{Scenario: "routine"})
	run(t, m, Opts{Scenario: "routine"})
	run(t, m, Opts{Scenario: "routine"})
	if m.Get(a.ID) != nil {
		t.Error("oldest run kept")
	}
}

func intp(n int) *int { return &n }

type finisher struct{ n int }

func (f *finisher) Name() string { return "gateway" }
func (f *finisher) Next(_ context.Context, _ provider.State, _ string) (provider.Proposal, error) {
	f.n++
	return provider.Proposal{Call: tools.Call{Tool: "finish", Args: map[string]any{"summary": "done"}}, Source: "model", DeclaresRisk: true}, nil
}

func TestModelCannotFinishEarlyAndHasAStepBudget(t *testing.T) {
	f := &finisher{}
	r := run(t, mgr(t, f), Opts{Scenario: "routine", Provider: "gateway"})
	s := r.Snapshot()
	if s.Status != "completed" || len(s.Commits) != 1 {
		t.Fatalf("%s %s", s.Status, s.Summary)
	}
	if f.n == 0 || f.n > MaxModelSteps {
		t.Fatalf("model called %d times, budget %d", f.n, MaxModelSteps)
	}
	var sawBudget bool
	for _, e := range s.Events {
		if e.Kind == "proposal" && strings.Contains(e.Note, "budget") {
			sawBudget = true
		}
	}
	if !sawBudget {
		t.Error("budget fallback not labelled")
	}
}
