package main

import (
	"fmt"
	"io"
	"time"

	"eventstep/internal/engine"
	"eventstep/internal/fn"
)

type scenario struct {
	Name, Status, Verdict string
	Chaos                 engine.Chaos
	Runs                  int // expected body executions of the injected step
}

var scenarios = []scenario{
	{"clean run", "completed", "healthy", engine.Chaos{}, 1},
	{"step fails twice", "completed", "transient-retry", engine.Chaos{Step: "draft-reply", Kind: "flaky", N: 2}, 3},
	{"worker killed after the model call", "completed", "worker-crash", engine.Chaos{Step: "draft-reply", Kind: "crash"}, 2},
	{"worker killed after the email left", "completed", "worker-crash", engine.Chaos{Step: "send-reply", Kind: "crash"}, 2},
	{"non-retryable error", "failed", "permanent-error", engine.Chaos{Step: "send-reply", Kind: "fatal"}, 1},
	{"dependency stays down", "failed", "retries-exhausted", engine.Chaos{Step: "draft-reply", Kind: "flaky", N: 99}, 4},
}

type result struct {
	Scenario string   `json:"scenario"`
	Pass     bool     `json:"pass"`
	Failures []string `json:"failures,omitempty"`
}

func wait(e *engine.Executor, id string) (engine.Run, []engine.Effect) {
	deadline := time.Now().Add(20 * time.Second)
	for {
		r, fx, _ := e.Snapshot(id)
		if r.Status == "completed" || r.Status == "failed" || time.Now().After(deadline) {
			return r, fx
		}
		time.Sleep(10 * time.Millisecond)
	}
}

// evaluate checks the delivery guarantees against real killed processes.
func evaluate(spawn engine.Spawner) ([]result, error) {
	cfg := engine.DefaultConfig()
	cfg.Backoff = 10 * time.Millisecond
	e, err := engine.New(cfg, spawn, "")
	if err != nil {
		return nil, err
	}
	defer e.Close()
	var out []result
	for _, s := range scenarios {
		ev := engine.Event{Name: fn.TicketEvent, Tenant: "eval", Data: map[string]string{"text": "checkout is down"}}
		id, _, err := e.Send(ev, s.Chaos, true)
		if err != nil {
			return nil, err
		}
		r, fx := wait(e, id)
		res := result{Scenario: s.Name}
		bad := func(f string, a ...any) { res.Failures = append(res.Failures, fmt.Sprintf(f, a...)) }
		if r.Status != s.Status {
			bad("status %s, want %s", r.Status, s.Status)
		}
		if v := engine.Diagnose(r).Verdict; v != s.Verdict {
			bad("diagnosis %s, want %s", v, s.Verdict)
		}
		step := s.Chaos.Step
		if step == "" {
			step = "classify"
		}
		if r.Executions[step] != s.Runs {
			bad("%s executed %d times, want %d", step, r.Executions[step], s.Runs)
		}
		if step != "classify" && r.Executions["classify"] != 1 {
			bad("completed step re-executed: classify ran %d times", r.Executions["classify"])
		}
		want := 0
		if s.Status == "completed" {
			want = 1
		}
		if len(fx) != want {
			bad("%d emails sent, want %d", len(fx), want)
		}
		res.Pass = len(res.Failures) == 0
		out = append(out, res)
	}
	ev := engine.Event{ID: "evt-dup", Name: fn.ExportEvent, Tenant: "eval"}
	a, _, _ := e.Send(ev, engine.Chaos{}, true)
	b, dup, _ := e.Send(ev, engine.Chaos{}, true)
	out = append(out, result{Scenario: "same event delivered twice", Pass: a == b && dup})
	return out, nil
}

func printEval(w io.Writer, res []result) int {
	code := 0
	for _, r := range res {
		mark := "PASS"
		if !r.Pass {
			mark, code = "FAIL", 1
		}
		fmt.Fprintf(w, "%s  %s %v\n", mark, r.Scenario, r.Failures)
	}
	return code
}
