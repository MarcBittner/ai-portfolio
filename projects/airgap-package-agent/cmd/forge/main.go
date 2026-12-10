package main

import (
	"context"
	"crypto/rand"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"log"
	"net/http"
	"os"
	"sync"
	"time"

	"forge/internal/forge"
)

//go:embed web/index.html
var page []byte

const maxRuns = 200

type server struct {
	mu      sync.Mutex
	runs    map[string]forge.Run
	order   []string
	gateway string
	slots   chan struct{}
}

func newServer(gateway string) *server {
	return &server{runs: map[string]forge.Run{}, gateway: gateway, slots: make(chan struct{}, 8)}
}

func (s *server) put(r forge.Run) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if _, ok := s.runs[r.ID]; !ok {
		s.order = append(s.order, r.ID)
		if len(s.order) > maxRuns {
			delete(s.runs, s.order[0])
			s.order = s.order[1:]
		}
	}
	s.runs[r.ID] = r
}

func (s *server) get(id string) (forge.Run, bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	r, ok := s.runs[id]
	return r, ok
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func (s *server) routes() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		_, _ = w.Write(page)
	})
	m.HandleFunc("GET /api/samples", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"samples": forge.Samples(), "model": s.gateway != ""})
	})
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, forge.RunEval()) })
	m.HandleFunc("POST /api/runs", s.start)
	m.HandleFunc("GET /api/runs/{id}", func(w http.ResponseWriter, r *http.Request) {
		run, ok := s.get(r.PathValue("id"))
		if !ok {
			fail(w, 404, "no such run")
			return
		}
		reply(w, 200, run)
	})
	m.HandleFunc("POST /api/runs/{id}/decision", s.decide)
	return m
}

func (s *server) start(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Sample, Target, Brain string
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&in) != nil {
		fail(w, 400, "bad request")
		return
	}
	sample, ok := forge.SampleByID(in.Sample)
	if !ok || (in.Target != forge.AirGapped && in.Target != forge.Connected) {
		fail(w, 400, "unknown sample or target")
		return
	}
	b := make([]byte, 12)
	_, _ = rand.Read(b)
	run := forge.Run{ID: hex.EncodeToString(b), Sample: sample.ID, Target: in.Target, Status: "running", Attempts: []forge.Attempt{}}
	var brain forge.Brain = forge.Scripted{}
	if in.Brain == "model" && s.gateway != "" {
		brain = forge.NewGateway(s.gateway, "forge-"+run.ID)
	}
	select {
	case s.slots <- struct{}{}:
	default:
		fail(w, 429, "busy, try again in a few seconds")
		return
	}
	s.put(run)
	go func() {
		defer func() { <-s.slots }()
		ctx, cancel := context.WithTimeout(context.Background(), 4*time.Minute)
		defer cancel()
		s.put(forge.Execute(ctx, run, sample, brain, s.put))
	}()
	reply(w, 202, run)
}

func (s *server) decide(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Name    string
		Approve bool
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 1024)).Decode(&in) != nil {
		fail(w, 400, "bad request")
		return
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	run, ok := s.runs[r.PathValue("id")]
	if !ok {
		fail(w, 404, "no such run")
		return
	}
	sample, _ := forge.SampleByID(run.Sample)
	next, err := forge.Decide(run, sample, in.Name, in.Approve)
	if err != nil {
		fail(w, 409, err.Error())
		return
	}
	s.runs[next.ID] = next
	reply(w, 200, next)
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "eval":
			e := forge.RunEval()
			for _, r := range e.Rows {
				fmt.Printf("%-5v %-11s %-36s want %-26s got %s\n", r.OK, r.Class, r.Case, r.Want, r.Got)
			}
			if !e.Pass {
				os.Exit(1)
			}
			return
		case "healthcheck":
			resp, err := http.Get("http://127.0.0.1:" + port + "/health")
			if err != nil || resp.StatusCode != 200 {
				os.Exit(1)
			}
			return
		}
	}
	srv := &http.Server{Addr: ":" + port, Handler: newServer(os.Getenv("LLM_GATEWAY_URL")).routes(), ReadHeaderTimeout: 10 * time.Second}
	log.Printf("listening on %s", port)
	log.Fatal(srv.ListenAndServe())
}
