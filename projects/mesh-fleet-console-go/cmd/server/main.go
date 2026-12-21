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

	"meshfleet/internal/mesh"
)

//go:embed web
var webFS embed.FS

const maxSessions = 200

type server struct {
	mu       sync.Mutex
	sessions map[string]*mesh.Network
	order    []string
}

func (s *server) net(r *http.Request) *mesh.Network {
	id := r.Header.Get("X-Session")
	if len(id) < 4 || len(id) > 40 {
		id = "shared"
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if n, ok := s.sessions[id]; ok {
		return n
	}
	if len(s.order) >= maxSessions {
		delete(s.sessions, s.order[0])
		s.order = s.order[1:]
	}
	n := mesh.New()
	s.sessions[id] = n
	s.order = append(s.order, id)
	return n
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code := http.StatusInternalServerError
	switch {
	case errors.Is(err, mesh.ErrInvalid):
		code = http.StatusUnprocessableEntity
	case errors.Is(err, mesh.ErrNotFound):
		code = http.StatusNotFound
	case errors.Is(err, mesh.ErrConflict):
		code = http.StatusConflict
	}
	write(w, code, map[string]string{"error": err.Error()})
}

func decode(w http.ResponseWriter, r *http.Request, v any) bool {
	r.Body = http.MaxBytesReader(w, r.Body, 8<<10)
	if err := json.NewDecoder(r.Body).Decode(v); err != nil {
		write(w, http.StatusBadRequest, map[string]string{"error": "body must be JSON under 8 KB"})
		return false
	}
	return true
}

func newMux() http.Handler {
	s := &server{sessions: map[string]*mesh.Network{}}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/v1/network", func(w http.ResponseWriter, r *http.Request) { write(w, 200, s.net(r).Snapshot()) })
	m.HandleFunc("GET /api/v1/events", func(w http.ResponseWriter, r *http.Request) { write(w, 200, s.net(r).Events()) })
	m.HandleFunc("POST /api/v1/peers", func(w http.ResponseWriter, r *http.Request) {
		var b struct{ Name, Site string }
		if !decode(w, r, &b) {
			return
		}
		p, replay, err := s.net(r).AddPeer(r.Header.Get("Idempotency-Key"), strings.TrimSpace(b.Name), strings.TrimSpace(b.Site))
		if err != nil {
			fail(w, err)
			return
		}
		code := http.StatusCreated
		if replay {
			w.Header().Set("Idempotent-Replay", "true")
			code = http.StatusOK
		}
		write(w, code, p)
	})
	m.HandleFunc("POST /api/v1/peers/{id}/state", func(w http.ResponseWriter, r *http.Request) {
		var b struct{ State string }
		if !decode(w, r, &b) {
			return
		}
		p, err := s.net(r).SetState(r.PathValue("id"), b.State)
		if err != nil {
			fail(w, err)
			return
		}
		write(w, 200, p)
	})
	m.HandleFunc("GET /api/v1/route", func(w http.ResponseWriter, r *http.Request) {
		rt, err := s.net(r).Route(r.URL.Query().Get("from"), r.URL.Query().Get("to"))
		if err != nil {
			fail(w, err)
			return
		}
		write(w, 200, rt)
	})
	m.HandleFunc("POST /api/v1/requirements", func(w http.ResponseWriter, r *http.Request) {
		var b struct{ Text string }
		if !decode(w, r, &b) {
			return
		}
		if len(strings.TrimSpace(b.Text)) < 8 || len(b.Text) > 600 {
			write(w, 422, map[string]string{"error": "requirement must be 8 to 600 characters"})
			return
		}
		write(w, 200, mesh.PlanFor(b.Text))
	})
	m.HandleFunc("POST /api/v1/reset", func(w http.ResponseWriter, r *http.Request) {
		id := r.Header.Get("X-Session")
		s.mu.Lock()
		delete(s.sessions, id)
		s.mu.Unlock()
		write(w, 200, s.net(r).Snapshot())
	})
	sub, _ := fs.Sub(webFS, "web")
	m.Handle("/", http.FileServer(http.FS(sub)))
	return m
}

func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	log.Fatal(http.ListenAndServe(":"+port, newMux()))
}
