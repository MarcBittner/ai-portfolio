package main

import (
	"embed"
	"encoding/json"
	"errors"
	"io/fs"
	"log"
	"net/http"
	"os"
	"strings"
	"sync"

	"cpdesk/internal/cp"
)

//go:embed web
var webFS embed.FS

const maxSessions = 200

type server struct {
	mu       sync.Mutex
	sessions map[string]*cp.Plane
	order    []string
}

func (s *server) plane(r *http.Request) *cp.Plane {
	id := r.Header.Get("X-Session")
	if len(id) < 4 || len(id) > 40 {
		id = "shared"
	}
	if p, ok := s.sessions[id]; ok {
		return p
	}
	if len(s.order) >= maxSessions {
		delete(s.sessions, s.order[0])
		s.order = s.order[1:]
	}
	p := cp.New()
	s.sessions[id] = p
	s.order = append(s.order, id)
	return p
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code := http.StatusInternalServerError
	switch {
	case errors.Is(err, cp.ErrInvalid):
		code = http.StatusUnprocessableEntity
	case errors.Is(err, cp.ErrNotFound):
		code = http.StatusNotFound
	case errors.Is(err, cp.ErrConflict):
		code = http.StatusConflict
	case errors.Is(err, cp.ErrRefused):
		code = http.StatusPreconditionFailed
	}
	write(w, code, map[string]string{"error": err.Error()})
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 8<<10)
	if err := json.NewDecoder(r.Body).Decode(v); err != nil {
		fail(w, errors.Join(cp.ErrInvalid, errors.New("body must be JSON under 8 KB")))
		return false
	}
	return true
}

// locked runs h with the session's plane while holding the server lock.
func (s *server) locked(h func(p *cp.Plane, w http.ResponseWriter, r *http.Request)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		h(s.plane(r), w, r)
	}
}

func newHandler() http.Handler {
	s := &server{sessions: map[string]*cp.Plane{}}
	mux := http.NewServeMux()
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })

	mux.HandleFunc("GET /api/v1/state", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		write(w, 200, map[string]any{
			"tick": p.Tick, "clusters": p.Clusters(), "events": p.Events,
			"freight": p.Promo.Freight, "stages": p.Promo.Stages, "invoice": p.Bill.Invoice(),
		})
	}))
	mux.HandleFunc("POST /api/v1/clusters", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		var in struct{ Name, Region, Size string }
		if !decode(w, r, &in) {
			return
		}
		c, replay, err := p.CreateCluster(r.Header.Get("Idempotency-Key"), in.Name, in.Region, in.Size)
		if err != nil {
			fail(w, err)
			return
		}
		if replay {
			w.Header().Set("Idempotent-Replay", "true")
			write(w, 200, c)
			return
		}
		write(w, 201, c)
	}))
	mux.HandleFunc("POST /api/v1/clusters/{id}/size", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		var in struct{ Size string }
		if !decode(w, r, &in) {
			return
		}
		c, err := p.Resize(r.PathValue("id"), in.Size)
		if err != nil {
			fail(w, err)
			return
		}
		write(w, 200, c)
	}))
	mux.HandleFunc("POST /api/v1/tick", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		p.Advance()
		write(w, 200, map[string]int{"tick": p.Tick})
	}))
	mux.HandleFunc("GET /api/v1/promotions/check", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		v, err := p.Promo.Check(r.URL.Query().Get("stage"), r.URL.Query().Get("freight"))
		if err != nil {
			fail(w, err)
			return
		}
		write(w, 200, v)
	}))
	mux.HandleFunc("POST /api/v1/promotions", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		var in struct{ Stage, Freight string }
		if !decode(w, r, &in) {
			return
		}
		v, err := p.Promo.Promote(in.Stage, in.Freight)
		if err != nil {
			fail(w, err)
			return
		}
		write(w, 200, v)
	}))
	mux.HandleFunc("POST /api/v1/promotions/rollback", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		var in struct{ Stage string }
		if !decode(w, r, &in) {
			return
		}
		st, err := p.Promo.Rollback(in.Stage)
		if err != nil {
			fail(w, err)
			return
		}
		write(w, 200, st)
	}))
	mux.HandleFunc("POST /api/v1/billing/events", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		var in struct{ Events []cp.Meter }
		if !decode(w, r, &in) {
			return
		}
		write(w, 200, p.Bill.Ingest(in.Events))
	}))
	mux.HandleFunc("POST /api/v1/billing/replay", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		write(w, 200, p.Bill.Replay())
	}))
	mux.HandleFunc("POST /api/v1/billing/orphan", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		write(w, 200, p.Bill.InjectOrphan())
	}))
	mux.HandleFunc("GET /api/v1/billing/invoice", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		write(w, 200, p.Bill.Invoice())
	}))
	mux.HandleFunc("POST /api/v1/reset", s.locked(func(p *cp.Plane, w http.ResponseWriter, r *http.Request) {
		id := r.Header.Get("X-Session")
		if len(id) < 4 || len(id) > 40 {
			id = "shared"
		}
		s.sessions[id] = cp.New()
		write(w, 200, map[string]string{"status": "reset"})
	}))

	sub, _ := fs.Sub(webFS, "web")
	mux.Handle("GET /", http.FileServer(http.FS(sub)))
	return mux
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Printf("listening on :%s", strings.TrimPrefix(port, ":"))
	log.Fatal(http.ListenAndServe(":"+port, newHandler()))
}
