package main

import (
	"embed"
	"encoding/json"
	"io/fs"
	"log"
	"net/http"
	"os"
	"time"
)

//go:embed web
var web embed.FS

type serviceView struct {
	Service
	Budget float64 `json:"budgetMinutes"`
	Left   float64 `json:"budgetLeft"`
}

func (b *Board) state() map[string]any {
	services := []serviceView{}
	for _, s := range b.Services {
		services = append(services, serviceView{*s, round2(s.Budget()), round2(s.BudgetLeft())})
	}
	incidents := b.Incidents
	if incidents == nil {
		incidents = []*Incident{}
	}
	return map[string]any{"services": services, "releases": b.Releases, "incidents": incidents, "delivery": b.Delivery()}
}

func Handler() http.Handler {
	b := &Board{}
	b.Seed()
	mux := http.NewServeMux()
	send := func(w http.ResponseWriter, code int, v any) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(code)
		_ = json.NewEncoder(w).Encode(v)
	}
	// act decodes the body, applies one change and answers with the whole board.
	act := func(f func(r *http.Request, in map[string]string) error) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			in := map[string]string{}
			if r.ContentLength != 0 {
				if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 256<<10)).Decode(&in); err != nil {
					send(w, 400, map[string]string{"error": "the request body is not valid JSON or is too large"})
					return
				}
			}
			b.mu.Lock()
			defer b.mu.Unlock()
			if err := f(r, in); err != nil {
				send(w, 409, map[string]string{"error": err.Error()})
				return
			}
			send(w, 200, b.state())
		}
	}
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { send(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/state", act(func(*http.Request, map[string]string) error { return nil }))
	mux.HandleFunc("POST /api/reset", act(func(*http.Request, map[string]string) error { b.Seed(); return nil }))
	mux.HandleFunc("POST /api/releases/{id}/check", act(func(r *http.Request, in map[string]string) error {
		return b.Check(r.PathValue("id"), in["plan"])
	}))
	mux.HandleFunc("POST /api/releases/{id}/roll", act(func(r *http.Request, _ map[string]string) error {
		return b.Roll(r.PathValue("id"))
	}))
	mux.HandleFunc("POST /api/incidents/{id}/close", act(func(r *http.Request, in map[string]string) error {
		return b.CloseIncident(r.PathValue("id"), in["cause"], in["action"], in["owner"])
	}))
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
	log.Printf("listening on :%s", port)
	server := &http.Server{Addr: ":" + port, Handler: Handler(), ReadHeaderTimeout: 10 * time.Second}
	log.Fatal(server.ListenAndServe())
}
