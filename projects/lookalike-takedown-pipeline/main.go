package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"
)

//go:embed static
var static embed.FS

func handler(p *Pipeline) http.Handler {
	mux := http.NewServeMux()
	reply := func(w http.ResponseWriter, code int, v any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		json.NewEncoder(w).Encode(v)
	}
	done := func(w http.ResponseWriter, err error) {
		switch {
		case err == nil:
			reply(w, http.StatusOK, p.State())
		case errors.Is(err, errNotFound):
			reply(w, http.StatusNotFound, map[string]string{"error": err.Error()})
		default:
			reply(w, http.StatusConflict, map[string]string{"error": err.Error()})
		}
	}
	body := func(w http.ResponseWriter, r *http.Request, v any) bool {
		if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(v) != nil {
			reply(w, http.StatusBadRequest, map[string]string{"error": "send a JSON body"})
			return false
		}
		return true
	}
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) { done(w, nil) })
	mux.HandleFunc("POST /api/cycle", func(w http.ResponseWriter, _ *http.Request) { p.RunCycle(); done(w, nil) })
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, _ *http.Request) { p.Reset(); done(w, nil) })
	mux.HandleFunc("POST /api/budget", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Cents int }
		if body(w, r, &in) {
			done(w, p.SetBudget(in.Cents))
		}
	})
	mux.HandleFunc("POST /api/sources/{id}/outage", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Down bool }
		if body(w, r, &in) {
			done(w, p.SetDown(r.PathValue("id"), in.Down))
		}
	})
	mux.HandleFunc("POST /api/cases/decision", func(w http.ResponseWriter, r *http.Request) {
		var in struct{ Key, Action string }
		if body(w, r, &in) {
			done(w, p.Decide(in.Key, in.Action))
		}
	})
	files, err := fs.Sub(static, "static")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(files))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: handler(NewPipeline()), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
