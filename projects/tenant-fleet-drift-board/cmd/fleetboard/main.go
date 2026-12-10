package main

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strings"
	"time"

	"tenant-fleet-drift-board/internal/fleet"
)

//go:embed web
var web embed.FS

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func look(w http.ResponseWriter, r *http.Request) (fleet.FirstLook, bool) {
	a, i, ok := fleet.Find(r.PathValue("id"))
	if !ok {
		reply(w, 404, map[string]string{"error": "no such alert"})
		return fleet.FirstLook{}, false
	}
	return fleet.Investigate(a, i), true
}

func routes() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/fleet", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"rings": fleet.Rings, "instances": fleet.Board(), "alerts": fleet.Alerts})
	})
	m.HandleFunc("GET /api/alerts/{id}", func(w http.ResponseWriter, r *http.Request) {
		if f, ok := look(w, r); ok {
			reply(w, 200, f)
		}
	})
	m.HandleFunc("POST /api/alerts/{id}/narrate", func(w http.ResponseWriter, r *http.Request) {
		if f, ok := look(w, r); ok {
			ip, _, _ := strings.Cut(r.Header.Get("x-forwarded-for"), ",")
			reply(w, 200, narrate(f, ip))
		}
	})
	sub, _ := fs.Sub(web, "web")
	m.Handle("GET /", http.FileServer(http.FS(sub)))
	return m
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	s := &http.Server{Addr: ":" + port, Handler: routes(), ReadHeaderTimeout: 5 * time.Second}
	log.Fatal(s.ListenAndServe())
}
