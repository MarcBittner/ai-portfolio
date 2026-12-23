// Command customer-environment-operator serves a simulated platform: environments, schema changes and a deploy pipeline.
package main

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strconv"
	"sync"
	"time"
)

//go:embed web
var web embed.FS

type server struct {
	mu sync.Mutex
	c  *Cluster
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	reply(w, http.StatusUnprocessableEntity, map[string]string{"error": err.Error()})
}

func routes() http.Handler {
	s := &server{c: NewCluster()}
	mux := http.NewServeMux()

	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /api/cluster", func(w http.ResponseWriter, _ *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		reply(w, 200, s.c)
	})
	mux.HandleFunc("POST /api/cluster/{action}", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Name, Size string }
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&in); err != nil {
			fail(w, err)
			return
		}
		s.mu.Lock()
		defer s.mu.Unlock()
		var err error
		switch r.PathValue("action") {
		case "apply":
			err = s.c.Apply(in.Name, in.Size)
		case "remove":
			err = s.c.Remove(in.Name)
		case "node":
			err = s.c.FailNode(in.Name)
		case "drift":
			err = s.c.Drift(in.Name)
		case "pass":
			if s.c.Pass() == 0 {
				s.c.log("Reconcile pass: nothing to change")
			}
		case "settle":
			s.c.log("Reconciled in %d pass(es)", s.c.Settle())
		case "reset":
			s.c = NewCluster()
		default:
			http.NotFound(w, r)
			return
		}
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, s.c)
	})
	mux.HandleFunc("GET /api/manifests", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		e := s.c.find(r.URL.Query().Get("name"))
		if e == nil {
			http.NotFound(w, r)
			return
		}
		reply(w, 200, map[string]string{"text": Manifests(e.Name, e.Size)})
	})

	mux.HandleFunc("GET /api/database", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"capacity": capacity(), "changes": changes})
	})
	mux.HandleFunc("GET /api/database/plan", func(w http.ResponseWriter, r *http.Request) {
		q, err := strconv.ParseFloat(r.URL.Query().Get("longQuery"), 64)
		if err != nil {
			fail(w, err)
			return
		}
		p, err := PlanChange(r.URL.Query().Get("change"), q)
		if err != nil {
			fail(w, err)
			return
		}
		reply(w, 200, p)
	})

	mux.HandleFunc("POST /api/pipeline", func(w http.ResponseWriter, r *http.Request) {
		var o Options
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&o); err != nil {
			fail(w, err)
			return
		}
		now, err := RunPipeline(o)
		if err != nil {
			fail(w, err)
			return
		}
		before, _ := RunPipeline(Options{Shards: 1, RunsPerDay: o.RunsPerDay})
		reply(w, 200, map[string]Run{"before": before, "after": now})
	})

	static, err := fs.Sub(web, "web")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(static))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: routes(), ReadHeaderTimeout: 10 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
