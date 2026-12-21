// Package engine is a small durable-execution runtime in the style of Temporal.
// Workflow code is ordinary Go that issues commands (activity, signal wait,
// timer). Every resolution is appended to an event history; a restarted worker
// rebuilds state by replaying the same code against that history, so a finished
// activity is never run twice and code that issues different commands fails loudly.
package engine

import (
	"fmt"
)

type Event struct {
	Seq     int    `json:"seq"`
	Kind    string `json:"kind"`
	Cmd     int    `json:"cmd"`
	Name    string `json:"name"`
	Attempt int    `json:"attempt,omitempty"`
	Result  string `json:"result,omitempty"`
	Err     string `json:"err,omitempty"`
	At      int    `json:"at"`
	Ref     int    `json:"ref,omitempty"`
}

const (
	EvStarted      = "WorkflowStarted"
	EvAttemptFail  = "ActivityAttemptFailed"
	EvDone         = "ActivityCompleted"
	EvFailed       = "ActivityFailed"
	EvSignal       = "SignalReceived"
	EvSignalUsed   = "SignalConsumed"
	EvTimer        = "TimerFired"
	EvFinished     = "WorkflowCompleted"
	EvWorkflowFail = "WorkflowFailed"
)

type Retry struct {
	Max       int
	BackoffSe int
}

// Exec runs one attempt of an activity. It reports the virtual seconds it took.
type Exec func(name string, attempt int, input string) (secs int, result string, err error)

type Workflow func(c *Ctx) (string, error)

type Status string

const (
	Running    Status = "running"
	Waiting    Status = "waiting"
	WorkerDown Status = "worker-down"
	Completed  Status = "completed"
	Failed     Status = "failed"
)

type Replay struct {
	Version  string `json:"version"`
	Replayed int    `json:"replayed"`
	Executed int    `json:"executed"`
	Error    string `json:"error,omitempty"`
}

type Run struct {
	ID       string
	History  []Event
	Status   Status
	Waiting  string
	Result   string
	Error    string
	Clock    int
	Executed map[string]int
	Replays  []Replay

	exec    Exec
	crashAt func(name string, live int) bool
	live    int
}

type blocked struct{ signal string }
type crashed struct{}
type nondeterministic struct{ msg string }

func New(id string, exec Exec, crashAt func(name string, live int) bool) *Run {
	r := &Run{ID: id, Executed: map[string]int{}, exec: exec, crashAt: crashAt}
	r.append(Event{Kind: EvStarted, Cmd: -1, Name: id})
	return r
}

func (r *Run) append(e Event) int {
	e.Seq = len(r.History) + 1
	e.At = r.Clock
	r.History = append(r.History, e)
	return e.Seq
}

// Signal records a signal even while no worker is running.
func (r *Run) Signal(name, payload string) {
	r.append(Event{Kind: EvSignal, Cmd: -1, Name: name, Result: payload})
}

// Advance starts a worker: it replays the history and then runs new work until
// the workflow finishes, waits for a signal, or the worker dies.
func (r *Run) Advance(version string, wf Workflow) {
	rp := Replay{Version: version}
	before := r.liveTotal()
	c := &Ctx{r: r, replayed: &rp.Replayed}
	r.Status, r.Waiting, r.live = Running, "", 0
	func() {
		defer func() {
			switch v := recover().(type) {
			case nil:
			case blocked:
				r.Status, r.Waiting = Waiting, v.signal
			case crashed:
				r.Status = WorkerDown
			case nondeterministic:
				r.Status, r.Error = Failed, v.msg
				rp.Error = v.msg
			default:
				panic(v)
			}
		}()
		res, err := wf(c)
		if err != nil {
			r.Status, r.Error = Failed, err.Error()
			r.append(Event{Kind: EvWorkflowFail, Cmd: -1, Err: err.Error()})
			return
		}
		r.Status, r.Result = Completed, res
		r.append(Event{Kind: EvFinished, Cmd: -1, Result: res})
	}()
	rp.Executed = r.liveTotal() - before
	r.Replays = append(r.Replays, rp)
}

func (r *Run) liveTotal() int {
	n := 0
	for _, v := range r.Executed {
		n += v
	}
	return n
}

type Ctx struct {
	r        *Run
	next     int
	replayed *int
}

func (c *Ctx) find(cmd int, kinds ...string) (Event, bool) {
	for _, e := range c.r.History {
		if e.Cmd != cmd {
			continue
		}
		for _, k := range kinds {
			if e.Kind == k {
				return e, true
			}
		}
	}
	return Event{}, false
}

func (c *Ctx) mismatch(cmd int, want string, got Event) {
	panic(nondeterministic{fmt.Sprintf("command %d: history has %q (%s) but the workflow code now issues %q", cmd, got.Name, got.Kind, want)})
}

// Activity runs name with retries, or returns the recorded outcome on replay.
func (c *Ctx) Activity(name, input string, rp Retry) (string, error) {
	n := c.next
	c.next++
	if e, ok := c.find(n, EvDone, EvFailed); ok {
		if e.Name != name {
			c.mismatch(n, name, e)
		}
		*c.replayed++
		if e.Kind == EvFailed {
			return "", fmt.Errorf("%s", e.Err)
		}
		return e.Result, nil
	}
	var last error
	attempts := rp.Max
	if attempts < 1 {
		attempts = 1
	}
	for a := 1; a <= attempts; a++ {
		secs, res, err := c.r.exec(name, a, input)
		c.r.Clock += secs
		if err == nil {
			c.r.append(Event{Kind: EvDone, Cmd: n, Name: name, Attempt: a, Result: res})
			c.r.Executed[name]++
			c.r.live++
			if c.r.crashAt != nil && c.r.crashAt(name, c.r.live) {
				panic(crashed{})
			}
			return res, nil
		}
		last = err
		c.r.Executed[name]++
		if a < attempts {
			c.r.append(Event{Kind: EvAttemptFail, Cmd: n, Name: name, Attempt: a, Err: err.Error()})
			c.r.Clock += rp.BackoffSe * a
		}
	}
	c.r.append(Event{Kind: EvFailed, Cmd: n, Name: name, Attempt: attempts, Err: last.Error()})
	return "", last
}

// WaitSignal blocks until a signal with this name has been delivered.
func (c *Ctx) WaitSignal(name string) string {
	n := c.next
	c.next++
	if e, ok := c.find(n, EvSignalUsed); ok {
		if e.Name != name {
			c.mismatch(n, name, e)
		}
		*c.replayed++
		return e.Result
	}
	used := map[int]bool{}
	for _, e := range c.r.History {
		if e.Kind == EvSignalUsed {
			used[e.Ref] = true
		}
	}
	for _, e := range c.r.History {
		if e.Kind == EvSignal && e.Name == name && !used[e.Seq] {
			c.r.append(Event{Kind: EvSignalUsed, Cmd: n, Name: name, Result: e.Result, Ref: e.Seq})
			return e.Result
		}
	}
	panic(blocked{name})
}

// Sleep advances the run's virtual clock; on replay the timer is not waited again.
func (c *Ctx) Sleep(name string, secs int) {
	n := c.next
	c.next++
	if e, ok := c.find(n, EvTimer); ok {
		if e.Name != name {
			c.mismatch(n, name, e)
		}
		*c.replayed++
		return
	}
	c.r.Clock += secs
	c.r.append(Event{Kind: EvTimer, Cmd: n, Name: name})
}
