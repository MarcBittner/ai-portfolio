// Package server is the HTTP face of the harness: JSON API, SSE stream, static page.
package server

import (
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"net"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"harness/internal/engine"
	"harness/internal/eval"
	"harness/internal/provider"
	"harness/internal/scenario"
	"harness/internal/tools"
)

type Server struct {
	m          *engine.Manager
	gatewayURL string
	evalSem    chan struct{}

	mu       sync.Mutex
	gwRuns   map[string][]time.Time
	gwHourly int
}

func New(m *engine.Manager, gatewayURL string, static fs.FS) http.Handler {
	s := &Server{m: m, gatewayURL: gatewayURL, evalSem: make(chan struct{}, 1), gwRuns: map[string][]time.Time{}, gwHourly: 6}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/scenarios", s.scenarios)
	mux.HandleFunc("GET /api/tools", s.tools)
	mux.HandleFunc("POST /api/runs", s.create)
	mux.HandleFunc("GET /api/runs/{id}", s.get)
	mux.HandleFunc("GET /api/runs/{id}/trace", s.trace)
	mux.HandleFunc("GET /api/runs/{id}/stream", s.stream)
	mux.HandleFunc("POST /api/runs/{id}/decide", s.decide)
	mux.HandleFunc("POST /api/runs/{id}/resume", s.resume)
	mux.HandleFunc("GET /api/eval/prompt", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]string{"prompt": provider.DefaultPrompt})
	})
	mux.HandleFunc("POST /api/eval", s.eval)
	if static != nil {
		mux.Handle("GET /", http.FileServer(http.FS(static)))
	}
	return mux
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return h
}

func (s *Server) scenarios(w http.ResponseWriter, _ *http.Request) {
	type item struct {
		ID, Title, Task string
		Fault           int
	}
	var out []item
	for _, sc := range scenario.All() {
		out = append(out, item{sc.ID, sc.Title, sc.Task, sc.FaultStep})
	}
	writeJSON(w, 200, map[string]any{"scenarios": out, "gateway": s.gatewayURL != ""})
}

func (s *Server) tools(w http.ResponseWriter, _ *http.Request) {
	type item struct {
		Name, Description, Risk string
		Required                []string
	}
	var out []item
	for _, t := range tools.All() {
		out = append(out, item{t.Name, t.Description, string(t.Risk), t.Required})
	}
	writeJSON(w, 200, out)
}

func (s *Server) allowGateway(v string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	cut := time.Now().Add(-time.Hour)
	var keep []time.Time
	for _, t := range s.gwRuns[v] {
		if t.After(cut) {
			keep = append(keep, t)
		}
	}
	if len(keep) >= s.gwHourly {
		s.gwRuns[v] = keep
		return false
	}
	s.gwRuns[v] = append(keep, time.Now())
	return true
}

func (s *Server) create(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Scenario string `json:"scenario"`
		Provider string `json:"provider"`
		Prompt   string `json:"prompt"`
		NoFault  bool   `json:"no_fault"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10)).Decode(&req); err != nil {
		fail(w, 400, "bad JSON")
		return
	}
	v := visitor(r)
	if req.Provider == "gateway" && !s.allowGateway(v) {
		fail(w, 429, "live-model runs are limited per visitor; try the offline provider or come back later")
		return
	}
	o := engine.Opts{Scenario: req.Scenario, Provider: req.Provider, Prompt: req.Prompt, Visitor: v}
	if req.NoFault {
		neg := -1
		o.Fault = &neg
	}
	run, err := s.m.Create(o)
	switch {
	case errors.Is(err, engine.ErrBusy):
		fail(w, 503, err.Error())
	case err != nil:
		fail(w, 400, err.Error())
	default:
		writeJSON(w, 201, map[string]string{"id": run.ID})
	}
}

func (s *Server) run(w http.ResponseWriter, r *http.Request) *engine.Run {
	run := s.m.Get(r.PathValue("id"))
	if run == nil {
		fail(w, 404, "no such run")
	}
	return run
}

func (s *Server) get(w http.ResponseWriter, r *http.Request) {
	if run := s.run(w, r); run != nil {
		writeJSON(w, 200, run.Snapshot())
	}
}

func (s *Server) trace(w http.ResponseWriter, r *http.Request) {
	if run := s.run(w, r); run != nil {
		writeJSON(w, 200, run.Trace())
	}
}

func (s *Server) decide(w http.ResponseWriter, r *http.Request) {
	run := s.run(w, r)
	if run == nil {
		return
	}
	var req struct {
		Step     int    `json:"step"`
		Decision string `json:"decision"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&req); err != nil {
		fail(w, 400, "bad JSON")
		return
	}
	switch err := run.Decide(req.Step, req.Decision); {
	case errors.Is(err, engine.ErrAlreadyDecided):
		fail(w, 409, err.Error())
	case errors.Is(err, engine.ErrNoPending):
		fail(w, 409, err.Error())
	case err != nil:
		fail(w, 400, err.Error())
	default:
		writeJSON(w, 200, map[string]string{"ok": "decision recorded"})
	}
}

func (s *Server) resume(w http.ResponseWriter, r *http.Request) {
	run := s.run(w, r)
	if run == nil {
		return
	}
	if err := run.Resume(); err != nil {
		fail(w, 409, err.Error())
		return
	}
	writeJSON(w, 200, map[string]string{"ok": "resumed"})
}

func (s *Server) stream(w http.ResponseWriter, r *http.Request) {
	run := s.run(w, r)
	if run == nil {
		return
	}
	fl, ok := w.(http.Flusher)
	if !ok {
		fail(w, 500, "streaming unsupported")
		return
	}
	after := -1
	if v := r.Header.Get("Last-Event-ID"); v != "" {
		after, _ = strconv.Atoi(v)
	} else if v := r.URL.Query().Get("after"); v != "" {
		after, _ = strconv.Atoi(v)
	}
	w.Header().Set("content-type", "text/event-stream")
	w.Header().Set("cache-control", "no-cache")
	w.Header().Set("x-accel-buffering", "no")
	backlog, ch, cancel := run.Subscribe(after)
	defer cancel()
	send := func(e engine.Event) {
		b, _ := json.Marshal(e)
		fmt.Fprintf(w, "id: %d\nevent: %s\ndata: %s\n\n", e.N, e.Kind, b)
	}
	for _, e := range backlog {
		send(e)
	}
	fl.Flush()
	tick := time.NewTicker(15 * time.Second)
	defer tick.Stop()
	for {
		select {
		case e, open := <-ch:
			if !open {
				return
			}
			send(e)
			fl.Flush()
		case <-tick.C:
			fmt.Fprint(w, ": keepalive\n\n")
			fl.Flush()
		case <-r.Context().Done():
			return
		}
	}
}

func (s *Server) eval(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Prompt string `json:"prompt"`
	}
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&req)
	if len(req.Prompt) > 2000 {
		fail(w, 400, "prompt too long")
		return
	}
	select {
	case s.evalSem <- struct{}{}:
		defer func() { <-s.evalSem }()
	default:
		fail(w, 429, "an eval is already running")
		return
	}
	writeJSON(w, 200, eval.Run(req.Prompt))
}
