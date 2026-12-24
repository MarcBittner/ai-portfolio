package main

import (
	"crypto/rand"
	"embed"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"slices"
	"sync"

	"sitegrid/internal/fleet"
)

//go:embed web
var webFS embed.FS

const maxSessions = 200

type server struct {
	mu       sync.Mutex
	sessions map[string]*fleet.World
	order    []string
}

// world returns this visitor's copy of the fleet. Callers hold s.mu.
func (s *server) world(w http.ResponseWriter, r *http.Request) *fleet.World {
	if c, err := r.Cookie("sid"); err == nil {
		if wd, ok := s.sessions[c.Value]; ok {
			return wd
		}
	}
	b := make([]byte, 16)
	rand.Read(b)
	id := hex.EncodeToString(b)
	if len(s.order) >= maxSessions {
		delete(s.sessions, s.order[0])
		s.order = s.order[1:]
	}
	wd := fleet.New()
	s.sessions[id] = wd
	s.order = append(s.order, id)
	http.SetCookie(w, &http.Cookie{Name: "sid", Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode})
	return wd
}

type body struct {
	Site     string `json:"site"`
	Node     string `json:"node"`
	Kind     string `json:"kind"`
	Tenant   string `json:"tenant"`
	Priority string `json:"priority"`
	GPUs     int    `json:"gpus"`
	Hours    int    `json:"hours"`
}

type view struct {
	*fleet.World
	Alerts    []fleet.Alert           `json:"alerts"`
	Gates     []fleet.Gate            `json:"gates"`
	Forecasts map[string][]fleet.Hour `json:"forecasts"`
	Limits    map[string]float64      `json:"limits"`
	Plan      *fleet.Plan             `json:"plan,omitempty"`
}

func snapshot(wd *fleet.World, plan *fleet.Plan) view {
	v := view{World: wd, Alerts: wd.Alerts(), Gates: fleet.Gates, Forecasts: map[string][]fleet.Hour{}, Limits: map[string]float64{}, Plan: plan}
	for _, s := range wd.Sites {
		v.Forecasts[s.ID] = wd.Forecast(s, 0, 0, 12)
		v.Limits[s.ID] = s.LimitKW()
	}
	return v
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

var actions = map[string]func(*fleet.World, body) (*fleet.Plan, error){
	"jobs": func(wd *fleet.World, b body) (*fleet.Plan, error) {
		_, p, err := wd.Submit(b.Tenant, b.Priority, b.GPUs, b.Hours)
		return &p, err
	},
	"advance":   func(wd *fleet.World, _ body) (*fleet.Plan, error) { wd.Advance(); return nil, nil },
	"inject":    func(wd *fleet.World, b body) (*fleet.Plan, error) { return nil, wd.Inject(b.Site, b.Kind) },
	"provision": func(wd *fleet.World, b body) (*fleet.Plan, error) { return nil, wd.Provision(b.Node) },
	"bringup":   func(wd *fleet.World, b body) (*fleet.Plan, error) { return nil, wd.BringUp(b.Site) },
	"repair":    func(wd *fleet.World, b body) (*fleet.Plan, error) { return nil, wd.Repair(b.Node) },
}

func (s *server) handler() http.Handler {
	mux := http.NewServeMux()
	web, err := fs.Sub(webFS, "web")
	if err != nil {
		log.Fatal(err)
	}
	mux.Handle("GET /", http.FileServerFS(web))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]bool{"ok": true}) })
	locked := func(h func(http.ResponseWriter, *http.Request, *fleet.World)) http.HandlerFunc {
		return func(w http.ResponseWriter, r *http.Request) {
			w.Header().Set("Cache-Control", "private, no-store")
			s.mu.Lock()
			defer s.mu.Unlock()
			h(w, r, s.world(w, r))
		}
	}
	text := func(w http.ResponseWriter, t string) {
		w.Header().Set("Content-Type", "text/plain; charset=utf-8")
		w.Write([]byte(t))
	}
	mux.HandleFunc("GET /api/state", locked(func(w http.ResponseWriter, _ *http.Request, wd *fleet.World) {
		reply(w, 200, snapshot(wd, nil))
	}))
	mux.HandleFunc("GET /metrics", locked(func(w http.ResponseWriter, _ *http.Request, wd *fleet.World) { text(w, wd.Metrics()) }))
	mux.HandleFunc("GET /prometheus-rules", func(w http.ResponseWriter, _ *http.Request) { text(w, fleet.PrometheusRules()) })
	mux.HandleFunc("GET /api/audit/verify", locked(func(w http.ResponseWriter, r *http.Request, wd *fleet.World) {
		chain := slices.Clone(wd.Audit)
		if r.URL.Query().Get("tamper") == "1" && len(chain) > 1 {
			chain[len(chain)/2].Detail += " (edited)"
		}
		reply(w, 200, map[string]int{"entries": len(chain), "brokenAt": fleet.Verify(chain)})
	}))
	mux.HandleFunc("POST /api/{action}", locked(func(w http.ResponseWriter, r *http.Request, wd *fleet.World) {
		if r.PathValue("action") == "reset" {
			*wd = *fleet.New()
			reply(w, 200, snapshot(wd, nil))
			return
		}
		do, ok := actions[r.PathValue("action")]
		if !ok {
			reply(w, 404, map[string]string{"error": "not found"})
			return
		}
		var b body
		if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 2048)).Decode(&b); err != nil {
			reply(w, 400, map[string]string{"error": "send a JSON body"})
			return
		}
		plan, err := do(wd, b)
		switch {
		case errors.Is(err, fleet.ErrNotFound):
			reply(w, 404, map[string]string{"error": err.Error()})
		case err != nil:
			reply(w, 422, map[string]string{"error": err.Error()})
		default:
			reply(w, 200, snapshot(wd, plan))
		}
	}))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	s := &server{sessions: map[string]*fleet.World{}}
	log.Printf("listening on :%s", port)
	log.Fatal(http.ListenAndServe(":"+port, s.handler()))
}
