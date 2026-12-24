// Package api serves the console and drives the Temporal client and worker.
package api

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"net/http"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"time"

	enums "go.temporal.io/api/enums/v1"
	"go.temporal.io/sdk/client"
	"go.temporal.io/sdk/worker"

	"console/internal/evidence"
	"console/internal/flow"
	"console/internal/spec"
)

const (
	maxRuns   = 40
	maxActive = 6
	// A killed worker comes back by itself so one visitor cannot stall the next.
	revive = 90 * time.Second
)

type Server struct {
	tc     client.Client
	acts   *flow.Activities
	static string

	mu     sync.Mutex
	w      worker.Worker
	gen    int
	timer  *time.Timer
	runs   []run
	closed map[string]flow.State
}

type run struct {
	ID       string    `json:"id"`
	Pipeline string    `json:"pipeline"`
	Started  time.Time `json:"-"`
}

func New(tc client.Client, static string) (*Server, error) {
	s := &Server{tc: tc, static: static, acts: &flow.Activities{}, closed: map[string]flow.State{}}
	return s, s.startWorker()
}

func (s *Server) startWorker() error {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.w != nil {
		return nil
	}
	w := worker.New(s.tc, flow.TaskQueue, worker.Options{
		// Without this a dead worker's sticky queue delays its replacement by 5 s.
		StickyScheduleToStartTimeout:       time.Second,
		MaxConcurrentActivityExecutionSize: 40,
	})
	w.RegisterWorkflow(flow.Pipeline)
	w.RegisterActivity(s.acts.RunStep)
	if err := w.Start(); err != nil {
		return err
	}
	s.w, s.gen = w, s.gen+1
	if s.timer != nil {
		s.timer.Stop()
	}
	return nil
}

func (s *Server) stopWorker() {
	s.mu.Lock()
	defer s.mu.Unlock()
	if s.w == nil {
		return
	}
	s.w.Stop()
	s.w = nil
	s.timer = time.AfterFunc(revive, func() { _ = s.startWorker() })
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/pipelines", s.pipelines)
	m.HandleFunc("POST /api/check", s.check)
	m.HandleFunc("POST /api/runs", s.start)
	m.HandleFunc("GET /api/runs", s.list)
	m.HandleFunc("GET /api/runs/{id}", s.get)
	m.HandleFunc("POST /api/runs/{id}/approve", s.approve)
	m.HandleFunc("POST /api/runs/{id}/failed", s.failed)
	m.HandleFunc("POST /api/worker", s.workerControl)
	m.HandleFunc("POST /api/verify", s.verify)
	m.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		p := filepath.Join(s.static, filepath.Clean("/"+r.URL.Path))
		if fi, err := os.Stat(p); err != nil || fi.IsDir() {
			p = filepath.Join(s.static, "index.html")
		}
		http.ServeFile(w, r, p)
	})
	return m
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256<<10)).Decode(v); err != nil {
		fail(w, 400, "bad request body")
		return false
	}
	return true
}

type report struct {
	Pipeline spec.Pipeline  `json:"pipeline"`
	Findings []spec.Finding `json:"findings"`
	Path     spec.Path      `json:"path"`
	Fixed    spec.Path      `json:"fixed"`
	Savings  []spec.Saving  `json:"savings"`
}

func analyse(p spec.Pipeline, fixes []string) report {
	return report{p, spec.Check(p), spec.Critical(p), spec.Critical(spec.Apply(p, fixes)), spec.Savings(p, fixes)}
}

func (s *Server) pipelines(w http.ResponseWriter, _ *http.Request) {
	reply(w, 200, spec.Samples())
}

func (s *Server) check(w http.ResponseWriter, r *http.Request) {
	var in struct {
		YAML  string   `json:"yaml"`
		Fixes []string `json:"fixes"`
	}
	if !decode(w, r, &in) {
		return
	}
	p, err := spec.Parse(in.YAML)
	if err != nil {
		fail(w, 422, err.Error())
		return
	}
	reply(w, 200, analyse(p, in.Fixes))
}

func (s *Server) start(w http.ResponseWriter, r *http.Request) {
	var in struct {
		YAML   string   `json:"yaml"`
		Fixes  []string `json:"fixes"`
		Author string   `json:"author"`
		Break  string   `json:"break"`
	}
	if !decode(w, r, &in) {
		return
	}
	p, err := spec.Parse(in.YAML)
	if err != nil {
		fail(w, 422, err.Error())
		return
	}
	if spec.Blocked(spec.Check(p)) {
		fail(w, 422, "this template fails a change control and cannot run; see the findings")
		return
	}
	author := strings.TrimSpace(in.Author)
	if author == "" || len(author) > 40 {
		fail(w, 422, "give the change an author of 1 to 40 characters")
		return
	}
	if s.active(r.Context()) >= maxActive {
		fail(w, 409, "six runs are already in flight on this shared demo; approve or abandon one first")
		return
	}
	b := make([]byte, 4)
	_, _ = rand.Read(b)
	id := "run-" + hex.EncodeToString(b)
	commit := hex.EncodeToString(b) + "f"
	p = spec.Apply(p, in.Fixes)
	_, err = s.tc.ExecuteWorkflow(r.Context(), client.StartWorkflowOptions{ID: id, TaskQueue: flow.TaskQueue, WorkflowExecutionTimeout: time.Hour},
		flow.Pipeline, flow.Input{Pipeline: p, Author: author, Commit: commit[:7], Break: in.Break})
	if err != nil {
		fail(w, 424, "Temporal did not accept the run: "+err.Error())
		return
	}
	s.mu.Lock()
	s.runs = append([]run{{ID: id, Pipeline: p.Name, Started: time.Now()}}, s.runs...)
	for len(s.runs) > maxRuns {
		delete(s.closed, s.runs[len(s.runs)-1].ID)
		s.runs = s.runs[:maxRuns]
	}
	s.mu.Unlock()
	reply(w, 201, map[string]string{"id": id})
}

// state reads a run; with no worker a query cannot be answered, so it reports the last view.
func (s *Server) state(ctx context.Context, id string) (flow.State, error) {
	s.mu.Lock()
	cached, seen := s.closed[id]
	up := s.w != nil
	s.mu.Unlock()
	if seen && (!up || cached.Status != "running") {
		return cached, nil
	}
	if !up {
		return flow.State{Status: "running"}, nil
	}
	ctx, cancel := context.WithTimeout(ctx, 4*time.Second)
	defer cancel()
	v, err := s.tc.QueryWorkflowWithOptions(ctx, &client.QueryWorkflowWithOptionsRequest{WorkflowID: id, QueryType: flow.QueryState})
	var st flow.State
	if err == nil {
		err = v.QueryResult.Get(&st)
	}
	if err != nil {
		if seen {
			return cached, nil
		}
		return st, err
	}
	s.mu.Lock()
	s.closed[id] = st
	s.mu.Unlock()
	return st, nil
}

func (s *Server) snapshot() ([]run, bool, int) {
	s.mu.Lock()
	defer s.mu.Unlock()
	return append([]run{}, s.runs...), s.w != nil, s.gen
}

func (s *Server) active(ctx context.Context) int {
	runs, _, _ := s.snapshot()
	n := 0
	for _, r := range runs {
		d, err := s.tc.DescribeWorkflowExecution(ctx, r.ID, "")
		if err == nil && d.WorkflowExecutionInfo.Status == enums.WORKFLOW_EXECUTION_STATUS_RUNNING {
			n++
		}
	}
	return n
}

func needs(st flow.State, up bool) string {
	if st.Status != "running" {
		return st.Status
	}
	if !up {
		return "stalled: no worker"
	}
	for _, want := range []string{"failed", "needs-approval"} {
		for _, x := range st.Steps {
			if x.Status == want {
				return map[string]string{"failed": "failed: needs on-call", "needs-approval": "waiting for approval"}[want]
			}
		}
	}
	return "running"
}

func (s *Server) list(w http.ResponseWriter, r *http.Request) {
	runs, up, gen := s.snapshot()
	type row struct {
		run
		Status string `json:"status"`
		Author string `json:"author"`
	}
	out := []row{}
	for _, x := range runs {
		st, err := s.state(r.Context(), x.ID)
		status := "starting"
		if err == nil {
			status = needs(st, up)
		}
		out = append(out, row{x, status, st.Author})
	}
	reply(w, 200, map[string]any{"runs": out, "workerUp": up, "workerNumber": gen})
}

func (s *Server) known(id string) bool {
	runs, _, _ := s.snapshot()
	for _, r := range runs {
		if r.ID == id {
			return true
		}
	}
	return false
}

func (s *Server) get(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if !s.known(id) {
		fail(w, 404, "no such run")
		return
	}
	st, err := s.state(r.Context(), id)
	if err != nil {
		fail(w, 409, "the run has not started yet")
		return
	}
	applied, skipped := map[string]int{}, map[string]int{}
	var p spec.Pipeline
	for _, x := range st.Steps {
		applied[x.Name], skipped[x.Name] = s.acts.Applied(id, x.Name)
		sec := x.End - x.Start
		p.Steps = append(p.Steps, spec.Step{Name: x.Name, Deps: x.Deps, Seconds: sec})
	}
	_, up, _ := s.snapshot()
	path := spec.Path{Steps: []string{}}
	if st.Status == "passed" {
		path = spec.Critical(p)
	}
	reply(w, 200, map[string]any{"id": id, "state": st, "summary": needs(st, up), "applied": applied, "skipped": skipped, "path": path})
}

func (s *Server) signal(w http.ResponseWriter, r *http.Request, name string, payload any) {
	id := r.PathValue("id")
	if !s.known(id) {
		fail(w, 404, "no such run")
		return
	}
	if err := s.tc.SignalWorkflow(r.Context(), id, "", name, payload); err != nil {
		fail(w, 409, "the run is already closed")
		return
	}
	reply(w, 202, map[string]string{"status": "sent"})
}

func (s *Server) approve(w http.ResponseWriter, r *http.Request) {
	var in flow.Approval
	if !decode(w, r, &in) {
		return
	}
	if strings.TrimSpace(in.Actor) == "" || len(in.Actor) > 40 {
		fail(w, 422, "give the approver's name, 1 to 40 characters")
		return
	}
	s.signal(w, r, flow.SignalApprove, in)
}

func (s *Server) failed(w http.ResponseWriter, r *http.Request) {
	var in flow.Decision
	if !decode(w, r, &in) {
		return
	}
	if (in.Action != "retry" && in.Action != "abandon") || len(in.Actor) > 40 {
		fail(w, 422, "action must be retry or abandon")
		return
	}
	s.signal(w, r, flow.SignalFailed, in)
}

func (s *Server) workerControl(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Action string `json:"action"`
	}
	if !decode(w, r, &in) {
		return
	}
	var err error
	switch in.Action {
	case "stop":
		s.stopWorker()
	case "start":
		err = s.startWorker()
	default:
		err = errors.New("action must be stop or start")
	}
	if err != nil {
		fail(w, 409, err.Error())
		return
	}
	_, up, gen := s.snapshot()
	reply(w, 200, map[string]any{"workerUp": up, "workerNumber": gen})
}

func (s *Server) verify(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Events []evidence.Event `json:"events"`
	}
	if !decode(w, r, &in) {
		return
	}
	if len(in.Events) == 0 {
		fail(w, 422, "no events in this file")
		return
	}
	reply(w, 200, map[string]int{"records": len(in.Events), "brokenAt": evidence.Verify(in.Events)})
}
