package main

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"os"

	"workbench/internal/dag"
	"workbench/internal/engine"
	"workbench/internal/ship"
)

//go:embed all:web
var webFS embed.FS

type server struct {
	store *ship.Store
	specs map[string]dag.Spec
}

func newServer() http.Handler {
	s := &server{store: ship.NewStore(), specs: map[string]dag.Spec{}}
	for _, sp := range dag.Samples() {
		s.specs[sp.Name] = sp
	}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/pipelines", s.pipelines)
	mux.HandleFunc("POST /api/plan", s.plan)
	mux.HandleFunc("GET /api/scenarios", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, ship.Scenarios) })
	mux.HandleFunc("POST /api/runs", s.startRun)
	mux.HandleFunc("GET /api/runs/{id}", s.getRun)
	mux.HandleFunc("POST /api/runs/{id}/signal", s.signal)
	mux.HandleFunc("POST /api/runs/{id}/worker", s.worker)
	sub, _ := fs.Sub(webFS, "web")
	mux.Handle("/", http.FileServerFS(sub))
	return limit(mux)
}

func limit(h http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		r.Body = http.MaxBytesReader(w, r.Body, 1<<16)
		h.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

type pipelineView struct {
	Spec    dag.Spec      `json:"spec"`
	Lint    []dag.Finding `json:"lint"`
	Plan    *dag.Plan     `json:"plan,omitempty"`
	PlanErr string        `json:"planError,omitempty"`
	Savings []dag.Saving  `json:"savings,omitempty"`
}

func view(sp dag.Spec) pipelineView {
	v := pipelineView{Spec: sp, Lint: dag.Lint(sp)}
	if v.Lint == nil {
		v.Lint = []dag.Finding{}
	}
	p, err := dag.Schedule(sp)
	if err != nil {
		v.PlanErr = err.Error()
		return v
	}
	v.Plan = &p
	v.Savings, _ = dag.Rank(sp)
	return v
}

func (s *server) pipelines(w http.ResponseWriter, r *http.Request) {
	var out []pipelineView
	for _, sp := range dag.Samples() {
		out = append(out, view(sp))
	}
	writeJSON(w, 200, out)
}

func (s *server) plan(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Name    string   `json:"name"`
		Options []string `json:"options"`
	}
	if json.NewDecoder(r.Body).Decode(&in) != nil {
		fail(w, 400, "bad json")
		return
	}
	sp, ok := s.specs[in.Name]
	if !ok {
		fail(w, 404, "unknown pipeline")
		return
	}
	valid := map[string]bool{}
	for _, o := range dag.Options {
		valid[o.ID] = true
	}
	for _, id := range in.Options {
		if !valid[id] {
			fail(w, 400, "unknown option "+id)
			return
		}
	}
	base, err := dag.Schedule(sp)
	if err != nil {
		fail(w, 422, err.Error())
		return
	}
	opt := dag.Apply(sp, in.Options)
	after, _ := dag.Schedule(opt)
	writeJSON(w, 200, map[string]any{"before": base, "after": after, "spec": opt})
}

type runView struct {
	ID       string          `json:"id"`
	Service  string          `json:"service"`
	Scenario ship.Scenario   `json:"scenario"`
	Status   engine.Status   `json:"status"`
	Waiting  string          `json:"waiting"`
	Result   string          `json:"result"`
	Error    string          `json:"error"`
	Clock    int             `json:"clock"`
	History  []engine.Event  `json:"history"`
	Executed map[string]int  `json:"executed"`
	Replays  []engine.Replay `json:"replays"`
	Zones    []ship.Zone     `json:"zones"`
}

func toView(e *ship.Entry) runView {
	r := e.Run
	return runView{r.ID, e.Service, e.Scenario, r.Status, r.Waiting, r.Result, r.Error, r.Clock,
		append([]engine.Event{}, r.History...), r.Executed, append([]engine.Replay{}, r.Replays...), ship.ZoneStates(r.History)}
}

func (s *server) startRun(w http.ResponseWriter, r *http.Request) {
	var in struct{ Service, Scenario string }
	if json.NewDecoder(r.Body).Decode(&in) != nil {
		fail(w, 400, "bad json")
		return
	}
	if _, ok := s.specs[in.Service]; !ok {
		fail(w, 404, "unknown service")
		return
	}
	e, err := s.store.Start(in.Service, in.Scenario)
	if err != nil {
		fail(w, 400, err.Error())
		return
	}
	writeJSON(w, 201, s.snapshot(e.Run.ID))
}

func (s *server) snapshot(id string) any {
	var v runView
	s.store.With(id, func(e *ship.Entry) error { v = toView(e); return nil })
	return v
}

func (s *server) getRun(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if _, ok := s.store.Get(id); !ok {
		fail(w, 404, "no such run")
		return
	}
	writeJSON(w, 200, s.snapshot(id))
}

func (s *server) signal(w http.ResponseWriter, r *http.Request) {
	var in struct{ Name, Payload string }
	if json.NewDecoder(r.Body).Decode(&in) != nil || in.Name != "approve-promotion" || (in.Payload != "approve" && in.Payload != "reject") {
		fail(w, 400, "signal must be approve-promotion with payload approve or reject")
		return
	}
	id := r.PathValue("id")
	err := s.store.With(id, func(e *ship.Entry) error {
		if e.Run.Status == engine.Completed || e.Run.Status == engine.Failed {
			return errFinished
		}
		e.Run.Signal(in.Name, in.Payload)
		return nil
	})
	respond(w, s, id, err)
}

func (s *server) worker(w http.ResponseWriter, r *http.Request) {
	var in struct{ Version string }
	if json.NewDecoder(r.Body).Decode(&in) != nil || (in.Version != "v1" && in.Version != "v2") {
		fail(w, 400, "version must be v1 or v2")
		return
	}
	id := r.PathValue("id")
	err := s.store.With(id, func(e *ship.Entry) error {
		if e.Run.Status == engine.Completed || e.Run.Status == engine.Failed {
			return errFinished
		}
		e.Run.Advance(in.Version, ship.Code(in.Version))
		return nil
	})
	respond(w, s, id, err)
}

type finished struct{}

func (finished) Error() string { return "the workflow already finished" }

var errFinished error = finished{}

func respond(w http.ResponseWriter, s *server, id string, err error) {
	switch err {
	case nil:
		writeJSON(w, 200, s.snapshot(id))
	case errFinished:
		fail(w, 409, err.Error())
	default:
		fail(w, 404, err.Error())
	}
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Printf("listening on :%s", port)
	log.Fatal(http.ListenAndServe(":"+port, newServer()))
}
