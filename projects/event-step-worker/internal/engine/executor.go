package engine

import (
	"bufio"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"sort"
	"sync"
	"time"
)

type Config struct {
	Capacity    int
	TenantLimit int
	MaxAttempts int
	Backoff     time.Duration
}

func DefaultConfig() Config {
	return Config{Capacity: 4, TenantLimit: 2, MaxAttempts: 4, Backoff: 400 * time.Millisecond}
}

// Proc is a running worker. Kill must end it without any chance to clean up.
type Proc struct {
	In   io.WriteCloser
	Out  io.Reader
	Kill func()
	PID  int
}

type Spawner func() (*Proc, error)

// Entry is one journal line.
type Entry struct {
	Seq     int             `json:"seq"`
	Ms      int64           `json:"ms"`
	Run     string          `json:"run"`
	Type    string          `json:"type"`
	Step    string          `json:"step,omitempty"`
	Attempt int             `json:"attempt,omitempty"`
	Note    string          `json:"note,omitempty"`
	Result  json.RawMessage `json:"result,omitempty"`
}

type Run struct {
	ID      string  `json:"id"`
	Event   Event   `json:"event"`
	Chaos   Chaos   `json:"chaos"`
	Status  string  `json:"status"` // queued | running | retrying | completed | failed
	Fair    bool    `json:"-"`
	Journal []Entry `json:"journal"`
	// Executions counts real calls of each step body, replays excluded.
	Executions map[string]int `json:"executions"`
	Replays    int            `json:"replays"`
	WaitMs     int64          `json:"wait_ms"`
	memo       map[string]json.RawMessage
	failures   map[string]int
	queuedAt   time.Time
	started    bool
}

type Effect struct {
	Key        string `json:"key"`
	Run        string `json:"run"`
	Text       string `json:"text"`
	Duplicates int    `json:"duplicates_blocked"`
}

type Executor struct {
	cfg     Config
	spawn   Spawner
	mu      sync.Mutex
	proc    *Proc
	gen     int
	runs    map[string]*Run
	order   []string
	queue   []string
	running map[string]string // run -> tenant
	events  map[string]string // event id -> run
	effects map[string]*Effect
	nextRun int
	start   time.Time
	Crashes int
	wal     *os.File
	closed  bool
}

func New(cfg Config, spawn Spawner, walPath string) (*Executor, error) {
	e := &Executor{cfg: cfg, spawn: spawn, runs: map[string]*Run{}, running: map[string]string{},
		events: map[string]string{}, effects: map[string]*Effect{}, start: time.Now()}
	if walPath != "" {
		f, err := os.OpenFile(walPath, os.O_CREATE|os.O_TRUNC|os.O_WRONLY|os.O_APPEND, 0o600)
		if err != nil {
			return nil, err
		}
		e.wal = f
	}
	e.mu.Lock()
	defer e.mu.Unlock()
	return e, e.boot()
}

func (e *Executor) boot() error {
	p, err := e.spawn()
	if err != nil {
		return err
	}
	e.proc = p
	e.gen++
	go e.read(p, e.gen)
	return nil
}

func (e *Executor) read(p *Proc, gen int) {
	sc := bufio.NewScanner(p.Out)
	sc.Buffer(make([]byte, 64<<10), 1<<20)
	for sc.Scan() {
		var m Msg
		if json.Unmarshal(sc.Bytes(), &m) != nil {
			continue
		}
		e.mu.Lock()
		if gen == e.gen {
			e.apply(m)
		}
		e.mu.Unlock()
	}
	e.lost(p, gen)
}

// lost handles a dead worker: requeue everything it held and start another.
func (e *Executor) lost(p *Proc, gen int) {
	p.Kill()
	e.mu.Lock()
	defer e.mu.Unlock()
	if gen != e.gen || e.closed {
		return
	}
	e.Crashes++
	held := make([]string, 0, len(e.running))
	for id := range e.running {
		held = append(held, id)
	}
	sort.Strings(held)
	e.running = map[string]string{}
	for _, id := range held {
		r := e.runs[id]
		r.Status = "queued"
		e.log(r, Entry{Type: "worker_lost", Note: fmt.Sprintf("worker pid %d died; lease released, run requeued", p.PID)})
	}
	e.queue = append(held, e.queue...)
	if err := e.boot(); err != nil {
		for _, id := range e.queue {
			e.runs[id].Status = "failed"
		}
		e.queue = nil
		return
	}
	e.dispatch()
}

func (e *Executor) log(r *Run, en Entry) {
	en.Seq, en.Run, en.Ms = len(r.Journal)+1, r.ID, time.Since(e.start).Milliseconds()
	r.Journal = append(r.Journal, en)
	if e.wal != nil {
		line, _ := json.Marshal(en)
		// The /tmp tmpfs is 64 MB, so the file is capped.
		if st, err := e.wal.Stat(); err == nil && st.Size() > 8<<20 {
			_ = e.wal.Truncate(0)
		}
		_, _ = e.wal.Write(append(line, '\n'))
		_ = e.wal.Sync()
	}
}

func (e *Executor) apply(m Msg) {
	r := e.runs[m.Run]
	if r == nil || e.running[m.Run] == "" {
		return
	}
	switch m.Type {
	case "start":
		r.Executions[m.Step]++
		e.log(r, Entry{Type: "step_started", Step: m.Step, Attempt: m.Attempt})
	case "done":
		r.memo[m.Step] = m.Result
		e.log(r, Entry{Type: "step_completed", Step: m.Step, Attempt: m.Attempt, Result: m.Result})
	case "effect":
		if old := e.effects[m.Key]; old != nil {
			old.Duplicates++
			e.log(r, Entry{Type: "effect_deduplicated", Step: m.Step, Note: "idempotency key " + m.Key + " already applied"})
		} else {
			e.effects[m.Key] = &Effect{Key: m.Key, Run: r.ID, Text: m.Text}
			e.log(r, Entry{Type: "effect_applied", Step: m.Step, Note: m.Text})
		}
	case "crash":
		e.log(r, Entry{Type: "crash_injected", Step: m.Step, Attempt: m.Attempt, Note: "SIGKILL before the step result was journaled"})
	case "fail":
		r.failures[m.Step]++
		e.log(r, Entry{Type: "step_failed", Step: m.Step, Attempt: m.Attempt, Note: m.Error})
		delete(e.running, r.ID)
		n := r.failures[m.Step]
		if m.Fatal || n >= e.cfg.MaxAttempts {
			r.Status = "failed"
			why := "attempts exhausted"
			if m.Fatal {
				why = "non-retryable error"
			}
			e.log(r, Entry{Type: "run_failed", Step: m.Step, Note: why})
		} else {
			wait := e.cfg.Backoff << (n - 1)
			r.Status = "retrying"
			e.log(r, Entry{Type: "retry_scheduled", Step: m.Step, Attempt: n + 1, Note: "backoff " + wait.String()})
			time.AfterFunc(wait, func() {
				e.mu.Lock()
				defer e.mu.Unlock()
				if !e.closed && r.Status == "retrying" {
					r.Status = "queued"
					e.queue = append(e.queue, r.ID)
					e.dispatch()
				}
			})
		}
		e.dispatch()
	case "finished":
		delete(e.running, r.ID)
		r.Status = "completed"
		e.log(r, Entry{Type: "run_completed"})
		e.dispatch()
	}
}

func (e *Executor) dispatch() {
	for len(e.running) < e.cfg.Capacity && len(e.queue) > 0 {
		perTenant := map[string]int{}
		for _, t := range e.running {
			perTenant[t]++
		}
		fair := e.runs[e.queue[0]].Fair
		i := Pick(e.queue, func(id string) string { return e.runs[id].Event.Tenant }, perTenant, e.cfg.TenantLimit, fair)
		if i < 0 {
			return
		}
		r := e.runs[e.queue[i]]
		e.queue = append(e.queue[:i], e.queue[i+1:]...)
		if !r.started {
			r.started = true
			r.WaitMs = time.Since(r.queuedAt).Milliseconds()
		}
		r.Status = "running"
		e.running[r.ID] = r.Event.Tenant
		job := Job{Run: r.ID, Event: r.Event, Chaos: r.Chaos, Memo: r.memo, Attempt: map[string]int{}}
		for s, n := range r.Executions {
			job.Attempt[s] = n
		}
		if len(r.memo) > 0 {
			r.Replays++
			e.log(r, Entry{Type: "replayed", Note: fmt.Sprintf("%d completed step(s) served from the journal", len(r.memo))})
		}
		line, _ := json.Marshal(job)
		// A write error means the worker is gone; its reader requeues the run.
		_, _ = e.proc.In.Write(append(line, '\n'))
	}
}

var ErrFull = errors.New("queue is full, try again shortly")

const maxRuns = 300

// Send triggers a run. The same event id never starts a second one.
func (e *Executor) Send(ev Event, chaos Chaos, fair bool) (string, bool, error) {
	e.mu.Lock()
	defer e.mu.Unlock()
	if id, ok := e.events[ev.ID]; ok && ev.ID != "" {
		return id, true, nil
	}
	if len(e.queue) >= 100 {
		return "", false, ErrFull
	}
	e.nextRun++
	id := fmt.Sprintf("run-%04d", e.nextRun)
	if ev.ID == "" {
		ev.ID = "evt-" + id
	}
	r := &Run{ID: id, Event: ev, Chaos: chaos, Fair: fair, Status: "queued", queuedAt: time.Now(),
		Executions: map[string]int{}, memo: map[string]json.RawMessage{}, failures: map[string]int{}}
	e.runs[id] = r
	e.events[ev.ID] = id
	e.order = append(e.order, id)
	e.evict()
	e.log(r, Entry{Type: "event_received", Note: ev.Name + " from " + ev.Tenant})
	e.queue = append(e.queue, id)
	e.dispatch()
	return id, false, nil
}

func (e *Executor) evict() {
	for len(e.order) > maxRuns {
		r := e.runs[e.order[0]]
		if r.Status != "completed" && r.Status != "failed" {
			return
		}
		delete(e.events, r.Event.ID)
		for k, f := range e.effects {
			if f.Run == r.ID {
				delete(e.effects, k)
			}
		}
		delete(e.runs, r.ID)
		e.order = e.order[1:]
	}
}

// Snapshot returns a copy that is safe to serialise.
func (e *Executor) Snapshot(id string) (Run, []Effect, bool) {
	e.mu.Lock()
	defer e.mu.Unlock()
	r := e.runs[id]
	if r == nil {
		return Run{}, nil, false
	}
	c := *r
	c.Journal = append([]Entry(nil), r.Journal...)
	c.Executions = map[string]int{}
	for k, v := range r.Executions {
		c.Executions[k] = v
	}
	fx := []Effect{}
	for _, f := range e.effects {
		if f.Run == id {
			fx = append(fx, *f)
		}
	}
	sort.Slice(fx, func(i, j int) bool { return fx[i].Key < fx[j].Key })
	return c, fx, true
}

// Worker reports the live worker pid and how many workers have died.
func (e *Executor) Worker() (pid, crashes int) {
	e.mu.Lock()
	defer e.mu.Unlock()
	return e.proc.PID, e.Crashes
}

// KillWorker kills the live worker; recovery is automatic.
func (e *Executor) KillWorker() int {
	e.mu.Lock()
	p := e.proc
	e.mu.Unlock()
	p.Kill()
	return p.PID
}

func (e *Executor) Close() {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.closed = true
	e.proc.Kill()
	if e.wal != nil {
		e.wal.Close()
	}
}
