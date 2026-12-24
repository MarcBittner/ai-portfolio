package flow

import (
	"testing"
	"time"

	"go.temporal.io/sdk/testsuite"

	"console/internal/evidence"
	"console/internal/spec"
)

func run(t *testing.T, brk string, script func(*testsuite.TestWorkflowEnvironment)) (State, *Activities) {
	t.Helper()
	p, err := spec.Parse(spec.Samples()["checkout-api"])
	if err != nil {
		t.Fatal(err)
	}
	for i := range p.Steps {
		p.Steps[i].Seconds = 1
	}
	var s testsuite.WorkflowTestSuite
	env := s.NewTestWorkflowEnvironment()
	acts := &Activities{}
	env.RegisterActivity(acts.RunStep)
	script(env)
	env.ExecuteWorkflow(Pipeline, Input{Pipeline: p, Author: "dana", Commit: "abc123", Break: brk})
	if err := env.GetWorkflowError(); err != nil {
		t.Fatal(err)
	}
	var st State
	if err := env.GetWorkflowResult(&st); err != nil {
		t.Fatal(err)
	}
	return st, acts
}

func approve(env *testsuite.TestWorkflowEnvironment, actor string, after time.Duration) {
	env.RegisterDelayedCallback(func() {
		env.SignalWorkflow(SignalApprove, Approval{Step: "approve-production", Actor: actor})
	}, after)
}

func count(st State, typ string) (n int) {
	for _, e := range st.Events {
		if e.Type == typ {
			n++
		}
	}
	return
}

func TestAuthorCannotApprove(t *testing.T) {
	st, _ := run(t, "", func(env *testsuite.TestWorkflowEnvironment) {
		approve(env, " Dana ", time.Hour)
		approve(env, "lee", 2*time.Hour)
	})
	if st.Status != "passed" || count(st, "approval-refused") != 1 || count(st, "approved") != 1 {
		t.Fatalf("%s %+v", st.Status, st.Events)
	}
	if evidence.Verify(st.Events) != 0 {
		t.Fatal("evidence chain broken")
	}
}

func TestRetryRunsOnlyTheFailedStep(t *testing.T) {
	st, _ := run(t, "publish-image", func(env *testsuite.TestWorkflowEnvironment) {
		env.RegisterDelayedCallback(func() {
			env.SignalWorkflow(SignalFailed, Decision{Step: "publish-image", Actor: "lee", Action: "retry"})
		}, time.Hour)
		approve(env, "lee", 2*time.Hour)
	})
	if st.Status != "passed" || count(st, "step-failed") != 1 {
		t.Fatalf("%s %+v", st.Status, st.Events)
	}
	if n := count(st, "step-passed"); n != 8 {
		t.Fatalf("each step passes once, got %d", n)
	}
}

func TestAbandonSkipsDownstream(t *testing.T) {
	st, _ := run(t, "build", func(env *testsuite.TestWorkflowEnvironment) {
		env.RegisterDelayedCallback(func() {
			env.SignalWorkflow(SignalFailed, Decision{Step: "build", Actor: "lee", Action: "abandon"})
		}, time.Hour)
	})
	if st.Status != "abandoned" || st.Steps[len(st.Steps)-1].Status != "skipped" {
		t.Fatalf("%+v", st)
	}
}

func TestRedeliveredStepTakesEffectOnce(t *testing.T) {
	a := &Activities{}
	a.apply("run/deploy")
	a.apply("run/deploy")
	if applied, skipped := a.Applied("run", "deploy"); applied != 1 || skipped != 1 {
		t.Fatal(applied, skipped)
	}
}
