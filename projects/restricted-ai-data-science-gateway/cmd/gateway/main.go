package main

import (
	_ "embed"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"gateway/internal/gw"
)

//go:embed web/index.html
var index []byte

type server struct{ g *gw.Gateway }

func newServer(llm string) *server { return &server{gw.New(llm)} }

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func (s *server) routes() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) { w.Write([]byte("ok")) })
	m.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/" {
			http.NotFound(w, r)
			return
		}
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		w.Write(index)
	})
	m.HandleFunc("GET /api/workspaces", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"workspaces": s.g.Workspaces(), "datasets": s.g.Datasets()})
	})
	m.HandleFunc("PUT /api/workspaces/{id}/mode", func(w http.ResponseWriter, r *http.Request) {
		var b struct{ Mode string }
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&b) != nil {
			writeJSON(w, 400, map[string]string{"error": "bad json"})
			return
		}
		if err := s.g.SetMode(r.PathValue("id"), b.Mode); err != nil {
			writeJSON(w, 400, map[string]string{"error": err.Error()})
			return
		}
		writeJSON(w, 200, map[string]any{"workspaces": s.g.Workspaces()})
	})
	m.HandleFunc("POST /api/assist", func(w http.ResponseWriter, r *http.Request) {
		var rq gw.Request
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 8192)).Decode(&rq) != nil {
			writeJSON(w, 400, map[string]string{"error": "bad json"})
			return
		}
		rq.Ask = strings.TrimSpace(rq.Ask)
		if rq.Ask == "" || len(rq.Ask) > 500 {
			writeJSON(w, 400, map[string]string{"error": "ask must be 1 to 500 characters"})
			return
		}
		res, code := s.g.Assist(rq)
		writeJSON(w, code, res)
	})
	m.HandleFunc("GET /api/audit", func(w http.ResponseWriter, r *http.Request) {
		writeJSON(w, 200, map[string]any{"entries": s.g.Audit()})
	})
	return m
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if len(os.Args) > 1 {
		switch os.Args[1] {
		case "healthcheck":
			resp, err := http.Get("http://127.0.0.1:" + port + "/health")
			if err != nil || resp.StatusCode != 200 {
				os.Exit(1)
			}
			return
		case "eval":
			os.Exit(runEval())
		}
	}
	srv := &http.Server{Addr: ":" + port, Handler: newServer(os.Getenv("LLM_GATEWAY_URL")).routes(), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
