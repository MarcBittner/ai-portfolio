// Command airgap-gitops-promotion-desk serves the promotion board and its JSON API.
package main

import (
	_ "embed"
	"encoding/json"
	"log"
	"net/http"
	"os"
	"time"
)

//go:embed static/index.html
var page []byte

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func post[T any](f func(T) (any, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		var in T
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 64<<10)).Decode(&in); err != nil {
			reply(w, http.StatusBadRequest, map[string]string{"error": "invalid or oversized JSON"})
			return
		}
		out, err := f(in)
		if err != nil {
			reply(w, http.StatusConflict, map[string]string{"error": err.Error()})
			return
		}
		reply(w, http.StatusOK, out)
	}
}

type request struct {
	State  *State `json:"state"`
	Env    string `json:"env"`
	Action string `json:"action"`
}

func (r request) state() State {
	if r.State == nil {
		return Start()
	}
	return *r.State
}

func routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]bool{"ok": true}) })
	mux.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "text/html; charset=utf-8")
		_, _ = w.Write(page)
	})
	mux.HandleFunc("POST /api/view", post(func(r request) (any, error) { return Evaluate(r.state(), r.Env) }))
	mux.HandleFunc("POST /api/act", post(func(r request) (any, error) {
		s, err := Act(r.state(), r.Action, r.Env)
		if err != nil {
			return nil, err
		}
		return Evaluate(s, r.Env)
	}))
	mux.HandleFunc("POST /api/check", post(func(in struct {
		Manifests string `json:"manifests"`
		Zarf      string `json:"zarf"`
	}) (any, error) {
		return Analyze(in.Manifests, in.Zarf)
	}))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: routes(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second}
	log.Fatal(srv.ListenAndServe())
}
