// Package flow runs a parsed pipeline as one Temporal workflow.
package flow

import (
	"context"
	"errors"
	"fmt"
	"strings"
	"sync"
	"time"

	"go.temporal.io/sdk/activity"
	"go.temporal.io/sdk/temporal"
	"go.temporal.io/sdk/workflow"

	"console/internal/evidence"
	"console/internal/spec"
)

const (
	TaskQueue     = "pipelines"
	SignalApprove = "approve"
	SignalFailed  = "failed-step"
	QueryState    = "state"
	// One pipeline second lasts this long for real.
	Tick = 12 * time.Millisecond
)

type Input struct {
	Pipeline spec.Pipeline
	Author   string
	Commit   string
	// Break names a step that fails until an engineer retries it.
	Break string
}

type Approval struct {
	Step, Actor string
}

type Decision struct {
	Step, Actor, Action string
}

type StepState struct {
	Name     string   `json:"name"`
	Deps     []string `json:"deps"`
	Gate     bool     `json:"gate"`
	Status   string   `json:"status"`
	Start    int      `json:"start"`
	End      int      `json:"end"`
	Attempts int      `json:"attempts"`
	Error    string   `json:"error,omitempty"`
}

type State struct {
	Pipeline string           `json:"pipeline"`
	Author   string           `json:"author"`
	Commit   string           `json:"commit"`
	Status   string           `json:"status"`
	Steps    []StepState      `json:"steps"`
	Events   []evidence.Event `json:"events"`
}

type StepInput struct {
	Run, Step, Image string
	Seconds          int
	Fail             bool
}

// Activities keeps what each step has applied, outside Temporal's own history.
type Activities struct {
	mu      sync.Mutex
	applied map[string]int
	skipped map[string]int
}

// Applied reports how often a step took effect, and how often a second delivery was ignored.
func (a *Activities) Applied(run, step string) (int, int) {
	a.mu.Lock()
	defer a.mu.Unlock()
	return a.applied[run+"/"+step], a.skipped[run+"/"+step]
}

// apply takes effect once per run and step: Temporal delivers a task at least once,
// so a worker that dies before reporting back means the same step arrives again.
func (a *Activities) apply(key string) {
	a.mu.Lock()
	defer a.mu.Unlock()
	if a.applied == nil {
		a.applied, a.skipped = map[string]int{}, map[string]int{}
	}
	if a.applied[key] > 0 {
		a.skipped[key]++
		return
	}
	a.applied[key] = 1
}

func (a *Activities) RunStep(ctx context.Context, in StepInput) error {
	left := time.Duration(in.Seconds) * Tick
	for left > 0 {
		d := min(left, 250*time.Millisecond)
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(d):
		}
		left -= d
		activity.RecordHeartbeat(ctx)
	}
	if in.Fail {
		return fmt.Errorf("%s exited 1: the registry refused the connection", in.Step)
	}
	a.apply(in.Run + "/" + in.Step)
	return nil
}

func Pipeline(ctx workflow.Context, in Input) (State, error) {
	st := State{Pipeline: in.Pipeline.Name, Author: in.Author, Commit: in.Commit, Status: "running"}
	idx := map[string]int{}
	for i, s := range in.Pipeline.Steps {
		idx[s.Name] = i
		st.Steps = append(st.Steps, StepState{Name: s.Name, Deps: s.Deps, Gate: s.Gate, Status: "waiting"})
	}
	note := func(typ, step, actor, detail string) {
		st.Events = evidence.Append(st.Events, evidence.Event{
			At: workflow.Now(ctx).UTC().Format(time.RFC3339), Type: typ, Step: step, Actor: actor, Detail: detail})
	}
	if err := workflow.SetQueryHandler(ctx, QueryState, func() (State, error) { return st, nil }); err != nil {
		return st, err
	}
	note("run-started", "", in.Author, "commit "+in.Commit)

	approvals := map[string]workflow.Channel{}
	decisions := map[string]workflow.Channel{}
	for _, s := range in.Pipeline.Steps {
		approvals[s.Name] = workflow.NewBufferedChannel(ctx, 8)
		decisions[s.Name] = workflow.NewBufferedChannel(ctx, 8)
	}
	workflow.Go(ctx, func(ctx workflow.Context) {
		ch := workflow.GetSignalChannel(ctx, SignalApprove)
		for {
			var a Approval
			ch.Receive(ctx, &a)
			i, ok := idx[a.Step]
			switch {
			case !ok || !st.Steps[i].Gate || st.Steps[i].Status != "needs-approval":
			case strings.EqualFold(strings.TrimSpace(a.Actor), strings.TrimSpace(in.Author)):
				note("approval-refused", a.Step, a.Actor, "the author of a change cannot approve it")
			default:
				approvals[a.Step].SendAsync(a.Actor)
			}
		}
	})
	workflow.Go(ctx, func(ctx workflow.Context) {
		ch := workflow.GetSignalChannel(ctx, SignalFailed)
		for {
			var d Decision
			ch.Receive(ctx, &d)
			if i, ok := idx[d.Step]; ok && st.Steps[i].Status == "failed" {
				decisions[d.Step].SendAsync(d)
			}
		}
	})

	clock := map[string]int{}
	done := map[string]workflow.Future{}
	settle := map[string]workflow.Settable{}
	for _, s := range in.Pipeline.Steps {
		done[s.Name], settle[s.Name] = workflow.NewFuture(ctx)
	}
	abandoned := errors.New("abandoned")
	for _, step := range in.Pipeline.Steps {
		s := step
		workflow.Go(ctx, func(ctx workflow.Context) {
			me := &st.Steps[idx[s.Name]]
			for _, d := range s.Deps {
				if err := done[d].Get(ctx, nil); err != nil {
					me.Status = "skipped"
					settle[s.Name].SetError(abandoned)
					return
				}
				me.Start = max(me.Start, clock[d])
			}
			if s.Gate {
				me.Status = "needs-approval"
				note("approval-requested", s.Name, "", "")
				var actor string
				approvals[s.Name].Receive(ctx, &actor)
				note("approved", s.Name, actor, "")
			}
			broken := s.Name == in.Break
			for !s.Gate {
				me.Status = "running"
				opts := workflow.ActivityOptions{
					ActivityID:          s.Name,
					StartToCloseTimeout: 2 * time.Minute,
					HeartbeatTimeout:    3 * time.Second,
					RetryPolicy: &temporal.RetryPolicy{
						InitialInterval: 500 * time.Millisecond, BackoffCoefficient: 2,
						MaximumAttempts: int32(s.Retries) + 1,
					},
				}
				// A lost worker is not the step's fault, so it gets attempts even with no retryStrategy.
				opts.RetryPolicy.MaximumAttempts = max(opts.RetryPolicy.MaximumAttempts, 3)
				var a *Activities
				err := workflow.ExecuteActivity(workflow.WithActivityOptions(ctx, opts), a.RunStep, StepInput{
					Run: workflow.GetInfo(ctx).WorkflowExecution.ID, Step: s.Name, Image: s.Image,
					Seconds: s.Seconds, Fail: broken,
				}).Get(ctx, nil)
				me.Attempts++
				if err == nil {
					break
				}
				me.Status, me.Error = "failed", rootMessage(err)
				note("step-failed", s.Name, "", me.Error)
				var d Decision
				decisions[s.Name].Receive(ctx, &d)
				if d.Action != "retry" {
					note("abandoned", s.Name, d.Actor, "")
					settle[s.Name].SetError(abandoned)
					return
				}
				note("retry-requested", s.Name, d.Actor, "only this step runs again")
				me.Error, broken = "", false
			}
			me.Status, me.End = "passed", me.Start+s.Seconds
			clock[s.Name] = me.End
			if !s.Gate {
				note("step-passed", s.Name, "", s.Image)
			}
			settle[s.Name].Set(nil, nil)
		})
	}
	ok := true
	for _, s := range in.Pipeline.Steps {
		if err := done[s.Name].Get(ctx, nil); err != nil {
			ok = false
		}
	}
	st.Status = "passed"
	if !ok {
		st.Status = "abandoned"
	}
	note("run-"+st.Status, "", "", "")
	return st, nil
}

func rootMessage(err error) string {
	var app *temporal.ApplicationError
	if errors.As(err, &app) {
		return app.Message()
	}
	return err.Error()
}
