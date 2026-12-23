// Command bare-metal-repair-desk serves the repair queue for a simulated fleet.
package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"sync"
	"time"
)

//go:embed static runbooks deploy
var files embed.FS

type Row struct {
	Fault
	Site     string   `json:"site"`
	Rack     string   `json:"rack"`
	Rented   bool     `json:"rented"`
	Title    string   `json:"title"`
	Alert    string   `json:"alert"`
	Action   string   `json:"action"`
	Runbook  string   `json:"runbook"`
	Impact   float64  `json:"impact_minutes"`
	Decision Decision `json:"decision"`
}

type State struct {
	Now     string          `json:"now"`
	Total   int             `json:"servers"`
	Counts  map[string]int  `json:"counts"`
	Budgets []SiteBudget    `json:"budgets"`
	Paged   map[string]bool `json:"paged"`
	Faults  []Row           `json:"faults"`
}

func (f *Fleet) State() State {
	st := State{Now: clock(f.now), Total: len(f.Servers), Counts: map[string]int{}, Budgets: f.Budgets(), Paged: f.paged}
	for _, id := range f.order {
		ft, s := f.Faults[id], f.Servers[id]
		k, d := kinds[ft.Kind], f.Decide(ft)
		st.Counts[d.Verdict]++
		st.Faults = append(st.Faults, Row{*ft, s.Site, s.Rack, s.Rented, k.Title, k.Alert, k.Action, k.Runbook, f.impactMinutes(ft), d})
	}
	return st
}

type app struct {
	mu    sync.Mutex
	fleet *Fleet
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func (a *app) act(fn func(*Fleet, *http.Request) (map[string]any, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		a.mu.Lock()
		defer a.mu.Unlock()
		out, err := fn(a.fleet, r)
		if errors.Is(err, errRefused) {
			reply(w, http.StatusConflict, map[string]any{"error": err.Error()})
			return
		}
		if out == nil {
			out = map[string]any{}
		}
		out["state"] = a.fleet.State()
		reply(w, http.StatusOK, out)
	}
}

func (a *app) routes() http.Handler {
	mux := http.NewServeMux()
	static, _ := fs.Sub(files, "static")
	mux.Handle("GET /", http.FileServer(http.FS(static)))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /metrics", func(w http.ResponseWriter, _ *http.Request) {
		a.mu.Lock()
		defer a.mu.Unlock()
		w.Header().Set("Content-Type", "text/plain; version=0.0.4")
		_, _ = w.Write([]byte(a.fleet.Metrics()))
	})
	text := func(path, contentType string) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			name := path
			if name == "" {
				name = "runbooks/" + r.PathValue("name") + ".md"
			}
			b, err := files.ReadFile(name)
			if err != nil {
				http.NotFound(w, r)
				return
			}
			w.Header().Set("Content-Type", contentType)
			_, _ = w.Write(b)
		}
	}
	mux.HandleFunc("GET /runbooks/{name}", text("", "text/plain; charset=utf-8"))
	mux.HandleFunc("GET /alerts.yml", text("deploy/alerts.yml", "text/plain; charset=utf-8"))
	mux.HandleFunc("GET /api/state", a.act(func(*Fleet, *http.Request) (map[string]any, error) { return nil, nil }))
	mux.HandleFunc("POST /api/reset", a.act(func(*Fleet, *http.Request) (map[string]any, error) {
		a.fleet = NewFleet()
		return nil, nil
	}))
	mux.HandleFunc("POST /api/run", a.act(func(f *Fleet, r *http.Request) (map[string]any, error) {
		ran, queued, err := f.Run(r.URL.Query().Get("server"))
		return map[string]any{"ran": ran, "queued": queued}, err
	}))
	mux.HandleFunc("POST /api/approve", a.act(func(f *Fleet, r *http.Request) (map[string]any, error) {
		return nil, f.Approve(r.URL.Query().Get("server"))
	}))
	mux.HandleFunc("POST /api/page", a.act(func(f *Fleet, r *http.Request) (map[string]any, error) {
		return nil, f.PageNetwork(r.URL.Query().Get("rack"))
	}))
	mux.HandleFunc("GET /api/review", a.act(func(f *Fleet, r *http.Request) (map[string]any, error) {
		md, err := f.Review(r.URL.Query().Get("server"))
		return map[string]any{"review": md}, err
	}))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	srv := &http.Server{Addr: ":" + port, Handler: (&app{fleet: NewFleet()}).routes(), ReadHeaderTimeout: 5 * time.Second}
	log.Printf("listening on %s", srv.Addr)
	log.Fatal(srv.ListenAndServe())
}
