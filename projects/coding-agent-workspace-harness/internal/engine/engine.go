// Package engine runs one agent task: an append-only event log is the only state, replayed to decide the next action.
package engine

import (
	"bufio"
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"
	"time"

	"harness/internal/ctxwin"
	"harness/internal/guard"
	"harness/internal/provider"
	"harness/internal/scenario"
	"harness/internal/tools"
	"harness/internal/workspace"
)

const (
	MaxSteps      = 14
	MaxModelSteps = 4
)

var (
	ErrNoPending      = errors.New("no step is waiting for approval")
	ErrAlreadyDecided = errors.New("step already decided")
	ErrBadDecision    = errors.New("decision must be approve or reject")
	ErrNotCrashed     = errors.New("run has not crashed")
	ErrBusy           = errors.New("too many active runs")
)

type Config struct {
	DataDir   string
	StepDelay time.Duration
	Budget    int
	MaxRuns   int
	Gateway   provider.Provider
}

type Opts struct {
	Scenario   string
	Provider   string
	Prompt     string
	Fault      *int
	FaultPhase string
	Expose     bool
	Visitor    string
}

type Manager struct {
	cfg  Config
	mu   sync.Mutex
	runs map[string]*Run
	ord  []string
}

func NewManager(cfg Config) *Manager {
	if cfg.Budget == 0 {
		cfg.Budget = 1500
	}
	if cfg.MaxRuns == 0 {
		cfg.MaxRuns = 40
	}
	_ = os.MkdirAll(cfg.DataDir, 0o755)
	return &Manager{cfg: cfg, runs: map[string]*Run{}}
}

type Run struct {
	ID      string
	m       *Manager
	dir     string
	ws      *workspace.Workspace
	prov    provider.Provider
	sc      scenario.Scenario
	visitor string

	mu      sync.Mutex
	events  []Event
	subs    map[chan Event]struct{}
	running bool
	idle    chan struct{}
}

func (m *Manager) Create(o Opts) (*Run, error) {
	sc, ok := scenario.Get(o.Scenario)
	if !ok {
		return nil, fmt.Errorf("unknown scenario %q", o.Scenario)
	}
	if o.Provider == "" {
		o.Provider = "offline"
	}
	if o.Provider == "gateway" && m.cfg.Gateway == nil {
		return nil, errors.New("gateway provider is not configured")
	}
	if o.Provider != "offline" && o.Provider != "gateway" {
		return nil, fmt.Errorf("unknown provider %q", o.Provider)
	}
	if o.Prompt == "" {
		o.Prompt = provider.DefaultPrompt
	}
	if len(o.Prompt) > 2000 {
		return nil, errors.New("prompt too long")
	}
	if o.Fault == nil && sc.FaultStep >= 0 && o.Scenario == "crash" {
		f := sc.FaultStep
		o.Fault = &f
	}
	if o.FaultPhase == "" {
		o.FaultPhase = "after_effect"
	}
	m.mu.Lock()
	if err := m.evictLocked(); err != nil {
		m.mu.Unlock()
		return nil, err
	}
	id := newID()
	m.mu.Unlock()

	dir := filepath.Join(m.cfg.DataDir, id)
	ws, err := workspace.New(filepath.Join(dir, "ws"), sc.Seed)
	if err != nil {
		return nil, err
	}
	r := m.newRun(id, dir, ws, sc, o.Visitor)
	r.setProvider(o.Provider)
	r.emit(Event{Kind: "run_started", Scenario: o.Scenario, Provider: o.Provider, Prompt: o.Prompt, Task: sc.Task,
		Fault: o.Fault, FaultPhase: o.FaultPhase, Expose: o.Expose})
	m.mu.Lock()
	m.runs[id] = r
	m.ord = append(m.ord, id)
	m.mu.Unlock()
	r.Start()
	return r, nil
}

func (m *Manager) newRun(id, dir string, ws *workspace.Workspace, sc scenario.Scenario, visitor string) *Run {
	return &Run{ID: id, m: m, dir: dir, ws: ws, sc: sc, visitor: visitor, subs: map[chan Event]struct{}{}}
}

func (r *Run) setProvider(name string) {
	if name == "gateway" {
		r.prov = r.m.cfg.Gateway
	} else {
		r.prov = provider.Scripted{}
	}
}

func (m *Manager) evictLocked() error {
	for len(m.ord) >= m.cfg.MaxRuns {
		evicted := false
		for i, id := range m.ord {
			r := m.runs[id]
			if r.isIdle() {
				_ = os.RemoveAll(r.dir)
				delete(m.runs, id)
				m.ord = append(m.ord[:i], m.ord[i+1:]...)
				evicted = true
				break
			}
		}
		if !evicted {
			return ErrBusy
		}
	}
	return nil
}

func (m *Manager) Get(id string) *Run {
	m.mu.Lock()
	defer m.mu.Unlock()
	return m.runs[id]
}

// Load rebuilds a run from its on-disk log and workspace, as a restarted process would.
func (m *Manager) Load(dir string) (*Run, error) {
	f, err := os.Open(filepath.Join(dir, "events.jsonl"))
	if err != nil {
		return nil, err
	}
	defer f.Close()
	var events []Event
	sc := bufio.NewScanner(f)
	sc.Buffer(make([]byte, 1<<20), 1<<20)
	for sc.Scan() {
		var e Event
		if json.Unmarshal(sc.Bytes(), &e) == nil {
			events = append(events, e)
		}
	}
	if len(events) == 0 || events[0].Kind != "run_started" {
		return nil, errors.New("log has no run_started")
	}
	spec, ok := scenario.Get(events[0].Scenario)
	if !ok {
		return nil, errors.New("unknown scenario in log")
	}
	r := m.newRun(filepath.Base(dir), dir, &workspace.Workspace{Root: filepath.Join(dir, "ws")}, spec, "")
	r.events = events
	r.setProvider(events[0].Provider)
	m.mu.Lock()
	m.runs[r.ID] = r
	m.ord = append(m.ord, r.ID)
	m.mu.Unlock()
	return r, nil
}

func newID() string {
	b := make([]byte, 4)
	_, _ = rand.Read(b)
	return hex.EncodeToString(b)
}

func (r *Run) emit(e Event) Event {
	r.mu.Lock()
	defer r.mu.Unlock()
	return r.emitLocked(e)
}

func (r *Run) emitLocked(e Event) Event {
	e.N = len(r.events)
	e.T = time.Now().UTC().Format("15:04:05.000")
	r.events = append(r.events, e)
	if f, err := os.OpenFile(filepath.Join(r.dir, "events.jsonl"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o644); err == nil {
		b, _ := json.Marshal(e)
		_, _ = f.Write(append(b, '\n'))
		_ = f.Close()
	}
	for ch := range r.subs {
		select {
		case ch <- e:
		default:
			delete(r.subs, ch)
			close(ch)
		}
	}
	return e
}

func (r *Run) view() *view {
	r.mu.Lock()
	defer r.mu.Unlock()
	return replay(r.events)
}

func (r *Run) isIdle() bool {
	r.mu.Lock()
	defer r.mu.Unlock()
	return !r.running
}

// Start launches the driver unless one is already running.
func (r *Run) Start() {
	r.mu.Lock()
	defer r.mu.Unlock()
	if r.running {
		return
	}
	r.running = true
	r.idle = make(chan struct{})
	go r.drive()
}

func (r *Run) drive() {
	for {
		for r.stepOnce() {
			if d := r.m.cfg.StepDelay; d > 0 {
				time.Sleep(d)
			}
		}
		r.mu.Lock()
		a := replay(r.events).next(MaxSteps)
		if a == actNone || a == actAwait {
			r.running = false
			close(r.idle)
			r.mu.Unlock()
			return
		}
		r.mu.Unlock()
	}
}

func (r *Run) WaitIdle() {
	r.mu.Lock()
	ch := r.idle
	running := r.running
	r.mu.Unlock()
	if running {
		<-ch
	}
}

func (r *Run) Decide(stepN int, decision string) error {
	if decision != "approve" && decision != "reject" {
		return ErrBadDecision
	}
	r.mu.Lock()
	v := replay(r.events)
	var s *step
	if stepN >= 0 && stepN < len(v.steps) {
		s = v.steps[stepN]
	}
	switch {
	case s == nil || !s.Needs:
		r.mu.Unlock()
		return ErrNoPending
	case s.Decision != "":
		r.mu.Unlock()
		return ErrAlreadyDecided
	case v.pending() == nil || v.pending().N != stepN:
		r.mu.Unlock()
		return ErrNoPending
	}
	r.emitLocked(Event{Kind: "decision", Step: stepN, Decision: decision})
	r.mu.Unlock()
	r.Start()
	return nil
}

func (r *Run) Resume() error {
	r.mu.Lock()
	if !replay(r.events).crashed {
		r.mu.Unlock()
		return ErrNotCrashed
	}
	r.emitLocked(Event{Kind: "resumed", Note: "replaying the log; effects are deduplicated by idempotency key"})
	r.mu.Unlock()
	r.Start()
	return nil
}

func (r *Run) key(n int) string { return fmt.Sprintf("%s:%d", r.ID, n) }

func (r *Run) stepOnce() bool {
	v := r.view()
	switch v.next(MaxSteps) {
	case actPropose:
		return r.propose(v)
	case actApply:
		s := v.steps[len(v.steps)-1]
		if s.Decision == "approve" {
			r.emit(Event{Kind: "intent", Step: s.N})
		} else {
			r.emit(Event{Kind: "result", Step: s.N, Status: "denied", Output: "rejected by a human"})
		}
		return true
	case actExecute:
		return r.execute(v, v.steps[len(v.steps)-1])
	case actClose:
		r.emit(Event{Kind: "step_done", Step: v.steps[len(v.steps)-1].N})
		return true
	}
	if v.next(MaxSteps) == actNone && !v.finished && !v.crashed && len(v.steps) >= MaxSteps {
		r.finish("failed", "step limit reached")
	}
	return false
}

func (r *Run) providerState(v *view) provider.State {
	st := provider.State{Scenario: v.start.Scenario, Task: v.start.Task, Prompt: v.start.Prompt}
	var items []ctxwin.Item
	for _, s := range v.steps {
		if !s.Done {
			continue
		}
		st.Done = append(st.Done, provider.Done{Call: s.Call, Output: s.Output, Raw: s.Raw, Blocked: s.Blocked, Denied: s.Denied, Failed: s.Failed})
		items = append(items, ctxwin.Item{Step: s.N, Call: s.Call.String(), Output: s.Output, Blocked: s.Blocked})
	}
	st.Window = ctxwin.Build(st.Prompt, st.Task, items, r.m.cfg.Budget)
	return st
}

func (r *Run) propose(v *view) bool {
	n := len(v.steps)
	st := r.providerState(v)
	r.emit(Event{Kind: "context", Step: n, Tokens: st.Window.Tokens, Budget: st.Window.Budget, Compacted: st.Window.Compacted})

	ctx, cancel := context.WithTimeout(context.Background(), 150*time.Second)
	defer cancel()
	var prop provider.Proposal
	var err error
	budgetUsed := false
	if r.prov.Name() != "offline" {
		modelSteps := 0
		for _, s := range v.steps {
			if s.Source == "model" || (s.Source == "offline fallback" && !strings.Contains(s.Note, "budget")) {
				modelSteps++
			}
		}
		budgetUsed = modelSteps >= MaxModelSteps
	}
	if !budgetUsed {
		prop, err = r.prov.Next(ctx, st, r.visitor)
	}
	if r.prov.Name() != "offline" {
		reason := ""
		switch {
		case budgetUsed:
			reason = fmt.Sprintf("model budget of %d steps per run used (shared gateway allowance)", MaxModelSteps)
		case err != nil:
			reason = err.Error()
		case len(st.Done) > 0 && prop.Call.Equal(st.Done[len(st.Done)-1].Call):
			reason = "model repeated the previous call"
		case prop.Call.Tool == "finish" && !r.taskDone():
			reason = "model tried to finish before the checks passed"
		}
		if reason != "" {
			fb, ferr := provider.Scripted{}.Next(ctx, st, r.visitor)
			if ferr != nil {
				r.finish("failed", ferr.Error())
				return false
			}
			fb.Source = "offline fallback"
			fb.Note = "model reply not used: " + reason
			fb.Tier, fb.Label = prop.Tier, prop.Label
			prop = fb
		}
	} else if err != nil {
		r.finish("failed", err.Error())
		return false
	}

	decl := prop.DeclaresRisk
	r.emit(Event{Kind: "proposal", Step: n, Tool: prop.Call.Tool, Args: prop.Call.Args, Source: prop.Source, Note: prop.Note,
		Tier: prop.Tier, Label: prop.Label, Declares: &decl})

	tool, _ := tools.Get(prop.Call.Tool)
	if errs := tools.Validate(tool, prop.Call.Args); len(errs) > 0 {
		r.emit(Event{Kind: "validation", Step: n, Errors: errs})
		r.emit(Event{Kind: "result", Step: n, Status: "error", Output: "invalid arguments: " + strings.Join(errs, "; ")})
		return true
	}
	r.emit(Event{Kind: "validation", Step: n})

	if tool.Name == "finish" {
		sum, _ := prop.Call.Args["summary"].(string)
		r.emit(Event{Kind: "step_done", Step: n})
		ok, detail := r.sc.Expect(r.ws)
		status := "completed"
		if !ok {
			status = "incomplete"
		}
		r.finish(status, sum+" ["+detail+"]")
		return false
	}
	if tool.Risk == tools.RiskApproval {
		if v.tainted {
			r.emit(Event{Kind: "blocked", Step: n, Rule: "taint", Reason: "an earlier tool result was withheld as hostile; actions that need approval are disabled for this run"})
			r.emit(Event{Kind: "result", Step: n, Status: "denied", Output: "denied: run is tainted by hostile tool output"})
			return true
		}
		r.emit(Event{Kind: "approval_required", Step: n, Tool: tool.Name, Args: prop.Call.Args})
		return false
	}
	r.emit(Event{Kind: "intent", Step: n})
	return true
}

func (r *Run) taskDone() bool {
	ok, _ := r.sc.Expect(r.ws)
	return ok
}

func (r *Run) execute(v *view, s *step) bool {
	if f := v.start.Fault; f != nil && *f == s.N && !v.spent && v.start.FaultPhase == "before_effect" {
		r.emit(Event{Kind: "crashed", Step: s.N, Reason: "process died after logging the intent, before the effect"})
		return false
	}
	out, failed := r.apply(s)
	if f := v.start.Fault; f != nil && *f == s.N && !v.spent && v.start.FaultPhase != "before_effect" {
		r.emit(Event{Kind: "crashed", Step: s.N, Reason: "process died after the effect, before the result was logged"})
		return false
	}
	ev := Event{Kind: "result", Step: s.N, Output: out}
	if failed {
		ev.Status = "error"
	} else if bad, rule := guard.Scan(out); bad {
		raw := ""
		if v.start.Expose {
			raw = out
		}
		r.emit(Event{Kind: "blocked", Step: s.N, Rule: rule, Reason: "tool output looked like instructions to the agent (" + rule + "); withheld and treated as untrusted data", Raw: raw})
		ev.Output = "[withheld by guard: " + rule + "]"
	}
	r.emit(ev)
	return true
}

func (r *Run) apply(s *step) (string, bool) {
	arg := func(k string) string { v, _ := s.Call.Args[k].(string); return v }
	fail := func(err error) (string, bool) { return err.Error(), true }
	switch s.Call.Tool {
	case "list_files":
		fs, err := r.ws.List(arg("path"))
		if err != nil {
			return fail(err)
		}
		return strings.Join(fs, "\n"), false
	case "read_file":
		c, err := r.ws.Read(arg("path"))
		if err != nil {
			return fail(err)
		}
		return c, false
	case "write_file":
		if err := r.ws.Write(arg("path"), arg("content")); err != nil {
			return fail(err)
		}
		return fmt.Sprintf("wrote %s (%d bytes)", arg("path"), len(arg("content"))), false
	case "delete_file":
		if err := r.ws.Delete(arg("path")); err != nil {
			return fail(err)
		}
		return "deleted " + arg("path"), false
	case "run_checks":
		p, n, f := r.ws.Checks()
		out := fmt.Sprintf("checks %d/%d passed", p, n)
		if len(f) > 0 {
			out += "\nfailing:\n" + strings.Join(f, "\n")
		}
		return out, false
	case "git_commit":
		rec, dup, err := r.ws.Commit(r.key(s.N), arg("message"))
		if err != nil {
			return fail(err)
		}
		if dup {
			return fmt.Sprintf("commit %s already recorded for this step; not repeated", rec.Tree[:7]), false
		}
		return fmt.Sprintf("committed %s: %s", rec.Tree[:7], rec.Message), false
	case "git_push":
		rec, dup, err := r.ws.Push(r.key(s.N), arg("branch"))
		if err != nil {
			return fail(err)
		}
		if dup {
			return "push already recorded for this step; not repeated", false
		}
		return fmt.Sprintf("pushed %s to %s (simulated remote)", rec.Head[:7], rec.Branch), false
	}
	return "unknown tool", true
}

func (r *Run) finish(status, out string) {
	r.emit(Event{Kind: "finished", Status: status, Output: out})
}

type Snapshot struct {
	ID       string                `json:"id"`
	Status   string                `json:"status"`
	Scenario string                `json:"scenario"`
	Provider string                `json:"provider"`
	Task     string                `json:"task"`
	Summary  string                `json:"summary,omitempty"`
	Pending  *Pending              `json:"pending,omitempty"`
	Events   []Event               `json:"events"`
	Files    map[string]string     `json:"files"`
	Commits  []workspace.CommitRec `json:"commits"`
	Pushes   []workspace.PushRec   `json:"pushes"`
	Digest   string                `json:"digest"`
}

type Pending struct {
	Step int            `json:"step"`
	Tool string         `json:"tool"`
	Args map[string]any `json:"args"`
}

func (r *Run) Snapshot() Snapshot {
	r.mu.Lock()
	events := append([]Event(nil), r.events...)
	running := r.running
	r.mu.Unlock()
	v := replay(events)
	status := "running"
	switch {
	case v.finished:
		status = v.status
	case v.crashed:
		status = "crashed"
	case v.pending() != nil:
		status = "awaiting_approval"
	case !running:
		status = "idle"
	}
	snap := Snapshot{ID: r.ID, Status: status, Scenario: v.start.Scenario, Provider: v.start.Provider, Task: v.start.Task,
		Summary: v.summary, Events: events, Files: map[string]string{}, Commits: r.ws.Commits(), Pushes: r.ws.Pushes(), Digest: r.ws.Digest()}
	for _, f := range r.ws.Files() {
		if c, err := r.ws.Read(f); err == nil {
			snap.Files[f] = c
		}
	}
	if p := v.pending(); p != nil {
		snap.Pending = &Pending{Step: p.N, Tool: p.Call.Tool, Args: p.Call.Args}
	}
	return snap
}

type TraceEntry struct {
	Step     int            `json:"step"`
	Tool     string         `json:"tool"`
	Args     map[string]any `json:"args"`
	Source   string         `json:"source"`
	Valid    bool           `json:"valid"`
	Errors   []string       `json:"errors,omitempty"`
	Approval string         `json:"approval,omitempty"`
	Output   string         `json:"output,omitempty"`
	Blocked  bool           `json:"blocked,omitempty"`
}

// Trace lists proposed tool calls in order with their validation outcome.
func (r *Run) Trace() []TraceEntry {
	v := r.view()
	out := make([]TraceEntry, 0, len(v.steps))
	for _, s := range v.steps {
		t := TraceEntry{Step: s.N, Tool: s.Call.Tool, Args: s.Call.Args, Source: s.Source, Valid: s.Valid, Errors: s.Errors, Output: s.Output, Blocked: s.Blocked}
		if s.Needs {
			t.Approval = "pending"
			if s.Decision != "" {
				t.Approval = s.Decision
			}
		}
		out = append(out, t)
	}
	sort.Slice(out, func(i, j int) bool { return out[i].Step < out[j].Step })
	return out
}

// Subscribe returns events after index `after` and a channel for later ones.
func (r *Run) Subscribe(after int) ([]Event, <-chan Event, func()) {
	r.mu.Lock()
	defer r.mu.Unlock()
	var backlog []Event
	if after+1 < len(r.events) {
		backlog = append(backlog, r.events[after+1:]...)
	}
	ch := make(chan Event, 256)
	r.subs[ch] = struct{}{}
	return backlog, ch, func() {
		r.mu.Lock()
		defer r.mu.Unlock()
		if _, ok := r.subs[ch]; ok {
			delete(r.subs, ch)
			close(ch)
		}
	}
}

// WaitAll blocks until no run has a driver goroutine active.
func (m *Manager) WaitAll() {
	m.mu.Lock()
	runs := make([]*Run, 0, len(m.runs))
	for _, r := range m.runs {
		runs = append(runs, r)
	}
	m.mu.Unlock()
	for _, r := range runs {
		r.WaitIdle()
	}
}
