package main

import (
	"context"
	"embed"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"

	"durablefleet/internal/copilot"
	"durablefleet/internal/engine"
	"durablefleet/internal/llm"
)

//go:embed web
var webFS embed.FS

const maxRuns = 30

type server struct {
	cfg  engine.Config
	chat llm.Chatter

	mu    sync.Mutex
	seq   int
	runs  map[string]*engine.Fleet
	order []string
}

func newServer(cfg engine.Config, chat llm.Chatter) *server {
	return &server{cfg: cfg, chat: chat, runs: map[string]*engine.Fleet{}}
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	return r.RemoteAddr
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]string{"status": "ok"})
	})
	mux.HandleFunc("GET /api/info", s.info)
	mux.HandleFunc("POST /api/runs", s.start)
	mux.HandleFunc("GET /api/runs/{id}", s.get)
	mux.HandleFunc("POST /api/runs/{id}/kill", s.kill)
	mux.HandleFunc("POST /api/runs/{id}/explain", s.explain)
	mux.HandleFunc("POST /api/triage", s.triage)
	mux.HandleFunc("GET /metrics", s.metrics)
	sub, _ := fs.Sub(webFS, "web")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return mux
}

func (s *server) info(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, 200, map[string]any{"steps": stepNames(), "tenants": engine.Tenants,
		"alerts": copilot.Alerts, "actions": copilot.Actions, "gateway": s.chat != nil,
		"slo": map[string]any{"target": s.cfg.SLOTarget, "latency_ms": s.cfg.SLOLatency.Milliseconds()}})
}

func stepNames() []string {
	var n []string
	for _, st := range engine.Steps {
		n = append(n, st.Name)
	}
	return n
}

func (s *server) start(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Mode   string `json:"mode"`
		Preset bool   `json:"preset"`
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&in); err != nil {
		writeJSON(w, 400, map[string]string{"error": "bad json"})
		return
	}
	mode := engine.Mode(in.Mode)
	if mode != engine.Durable && mode != engine.Naive {
		writeJSON(w, 400, map[string]string{"error": "mode must be durable or naive"})
		return
	}
	s.mu.Lock()
	running := 0
	for _, id := range s.order {
		if !s.runs[id].Snapshot().Done {
			running++
		}
	}
	if running >= 4 {
		s.mu.Unlock()
		writeJSON(w, 429, map[string]string{"error": "too many fleets running; wait a few seconds"})
		return
	}
	s.seq++
	id := "r" + strconv.Itoa(s.seq)
	f := engine.NewFleet(id, mode, s.cfg)
	s.runs[id] = f
	s.order = append(s.order, id)
	if len(s.order) > maxRuns {
		delete(s.runs, s.order[0])
		s.order = s.order[1:]
	}
	s.mu.Unlock()
	f.Start(in.Preset)
	writeJSON(w, 201, map[string]string{"id": id})
}

func (s *server) fleet(w http.ResponseWriter, r *http.Request) *engine.Fleet {
	s.mu.Lock()
	f := s.runs[r.PathValue("id")]
	s.mu.Unlock()
	if f == nil {
		writeJSON(w, 404, map[string]string{"error": "no such run"})
	}
	return f
}

func (s *server) get(w http.ResponseWriter, r *http.Request) {
	if f := s.fleet(w, r); f != nil {
		writeJSON(w, 200, f.Snapshot())
	}
}

func (s *server) kill(w http.ResponseWriter, r *http.Request) {
	f := s.fleet(w, r)
	if f == nil {
		return
	}
	var in struct{ Pod string }
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&in); err != nil || in.Pod == "" {
		writeJSON(w, 400, map[string]string{"error": "pod required"})
		return
	}
	if !f.Arm(engine.Fault{Pod: in.Pod, Step: -1}) {
		writeJSON(w, 409, map[string]string{"error": "pod is not running"})
		return
	}
	writeJSON(w, 202, map[string]string{"armed": in.Pod, "note": "the pod dies at its next cloud call, before the journal write"})
}

func (s *server) explain(w http.ResponseWriter, r *http.Request) {
	f := s.fleet(w, r)
	if f == nil {
		return
	}
	snap := f.Snapshot()
	if !snap.Done {
		writeJSON(w, 409, map[string]string{"error": "the run is still going"})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	writeJSON(w, 200, copilot.Explain(ctx, s.chat, snap.Summary, snap.Mode, visitor(r)))
}

func (s *server) triage(w http.ResponseWriter, r *http.Request) {
	var in struct{ Alert string }
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&in); err != nil || strings.TrimSpace(in.Alert) == "" {
		writeJSON(w, 400, map[string]string{"error": "alert required"})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 55*time.Second)
	defer cancel()
	writeJSON(w, 200, copilot.Classify(ctx, s.chat, in.Alert, visitor(r)))
}

func (s *server) metrics(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	ids := append([]string(nil), s.order...)
	s.mu.Unlock()
	var done, completed, failed, dup, leaked, deduped, killed int
	for _, id := range ids {
		s.mu.Lock()
		f := s.runs[id]
		s.mu.Unlock()
		if f == nil {
			continue
		}
		sn := f.Snapshot()
		if sn.Done {
			done++
		}
		completed += sn.Summary.Completed
		failed += sn.Summary.Failed
		dup += sn.Summary.DuplicateResources
		leaked += sn.Summary.LeakedResources
		deduped += sn.Summary.DedupedCalls
		killed += sn.Summary.PodsKilled
	}
	w.Header().Set("content-type", "text/plain; version=0.0.4")
	fmt.Fprintf(w, "# TYPE fleetlab_runs_finished gauge\nfleetlab_runs_finished %d\n", done)
	fmt.Fprintf(w, "# TYPE fleetlab_workflows gauge\nfleetlab_workflows{state=\"completed\"} %d\nfleetlab_workflows{state=\"failed\"} %d\n", completed, failed)
	fmt.Fprintf(w, "# TYPE fleetlab_duplicate_resources gauge\nfleetlab_duplicate_resources %d\n", dup)
	fmt.Fprintf(w, "# TYPE fleetlab_leaked_resources gauge\nfleetlab_leaked_resources %d\n", leaked)
	fmt.Fprintf(w, "# TYPE fleetlab_deduped_cloud_calls gauge\nfleetlab_deduped_cloud_calls %d\n", deduped)
	fmt.Fprintf(w, "# TYPE fleetlab_pods_killed gauge\nfleetlab_pods_killed %d\n", killed)
}

func main() {
	if len(os.Args) > 1 && os.Args[1] == "eval" {
		os.Exit(runEval())
	}
	var chat llm.Chatter
	if c := llm.New(os.Getenv("LLM_GATEWAY_URL")); c != nil {
		chat = c
	}
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: newServer(engine.DefaultConfig(), chat).routes(),
		ReadHeaderTimeout: 5 * time.Second}
	fmt.Println("fleetlab listening on :" + port)
	if err := srv.ListenAndServe(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
