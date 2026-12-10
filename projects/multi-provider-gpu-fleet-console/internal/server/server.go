// Package server is the HTTP API the console calls.
package server

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io/fs"
	"net/http"
	"strings"
	"sync"

	"multi-provider-gpu-fleet-console/internal/assist"
	"multi-provider-gpu-fleet-console/internal/authz"
	"multi-provider-gpu-fleet-console/internal/fleet"
)

const maxWorlds = 200

type Server struct {
	model  assist.Model
	signer authz.Signer
	web    fs.FS

	mu     sync.Mutex
	worlds map[string]*fleet.World
	order  []string
}

func New(model assist.Model, web fs.FS) *Server {
	return &Server{model: model, signer: authz.NewSigner(), web: web, worlds: map[string]*fleet.World{}}
}

// world returns the visitor's private demo state, creating it on first use.
func (s *Server) world(w http.ResponseWriter, r *http.Request) (string, *fleet.World) {
	s.mu.Lock()
	defer s.mu.Unlock()
	if c, err := r.Cookie("sid"); err == nil {
		if wd := s.worlds[c.Value]; wd != nil {
			return c.Value, wd
		}
	}
	b := make([]byte, 16)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	if len(s.order) >= maxWorlds {
		delete(s.worlds, s.order[0])
		s.order = s.order[1:]
	}
	s.worlds[id], s.order = fleet.New(), append(s.order, id)
	http.SetCookie(w, &http.Cookie{Name: "sid", Value: id, Path: "/", HttpOnly: true, SameSite: http.SameSiteLaxMode})
	return id, s.worlds[id]
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, err error) {
	code := http.StatusBadRequest
	switch {
	case errors.Is(err, fleet.ErrForbidden):
		code = http.StatusForbidden
	case errors.Is(err, fleet.ErrNotFound):
		code = http.StatusNotFound
	case errors.Is(err, fleet.ErrConflict):
		code = http.StatusConflict
	}
	reply(w, code, map[string]string{"error": err.Error()})
}

type handler func(w http.ResponseWriter, r *http.Request, sid string, wd *fleet.World, p authz.Person)

func (s *Server) auth(h handler) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		p, err := s.signer.Verify(strings.TrimPrefix(r.Header.Get("authorization"), "Bearer "))
		if err != nil {
			reply(w, 401, map[string]string{"error": "sign in again"})
			return
		}
		r.Body = http.MaxBytesReader(w, r.Body, 4096)
		sid, wd := s.world(w, r)
		h(w, r, sid, wd, p)
	}
}

func decode[T any](w http.ResponseWriter, r *http.Request) (T, bool) {
	var v T
	if err := json.NewDecoder(r.Body).Decode(&v); err != nil {
		fail(w, errors.New("bad request body"))
		return v, false
	}
	return v, true
}

func result(w http.ResponseWriter, v any, err error) {
	if err != nil {
		fail(w, err)
		return
	}
	reply(w, 200, v)
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]string{"status": "ok"})
	})
	m.Handle("GET /", http.FileServer(http.FS(s.web)))

	m.HandleFunc("GET /api/people", func(w http.ResponseWriter, _ *http.Request) {
		type row struct {
			authz.Person
			OrgName string   `json:"orgName"`
			Roles   []string `json:"roles"`
		}
		var out []row
		for _, p := range authz.People {
			out = append(out, row{p, authz.OrgNames[p.Org], authz.Roles(p)})
		}
		reply(w, 200, out)
	})
	// Stands in for the identity provider redirect: the demo lets you pick who you are.
	m.HandleFunc("POST /api/signin", func(w http.ResponseWriter, r *http.Request) {
		in, ok := decode[struct{ Person string }](w, r)
		if !ok {
			return
		}
		p, found := authz.Find(in.Person)
		if !found {
			fail(w, fleet.ErrNotFound)
			return
		}
		s.world(w, r)
		reply(w, 200, map[string]string{"token": s.signer.Issue(p)})
	})
	m.HandleFunc("POST /api/reset", s.auth(func(w http.ResponseWriter, _ *http.Request, sid string, _ *fleet.World, _ authz.Person) {
		s.mu.Lock()
		s.worlds[sid] = fleet.New()
		s.mu.Unlock()
		reply(w, 200, map[string]bool{"ok": true})
	}))
	m.HandleFunc("GET /api/state", s.auth(func(w http.ResponseWriter, _ *http.Request, _ string, wd *fleet.World, p authz.Person) {
		v, err := wd.Snapshot(p)
		result(w, v, err)
	}))
	m.HandleFunc("GET /api/clusters/{id}", s.auth(func(w http.ResponseWriter, r *http.Request, _ string, wd *fleet.World, p authz.Person) {
		v, err := wd.Open(p, r.PathValue("id"))
		result(w, v, err)
	}))
	m.HandleFunc("POST /api/offers", s.auth(func(w http.ResponseWriter, _ *http.Request, _ string, wd *fleet.World, p authz.Person) {
		v, err := wd.SellIdle(p)
		result(w, v, err)
	}))
	m.HandleFunc("POST /api/offers/{id}/recall", s.auth(func(w http.ResponseWriter, r *http.Request, _ string, wd *fleet.World, p authz.Person) {
		v, err := wd.Recall(p, r.PathValue("id"))
		result(w, v, err)
	}))
	m.HandleFunc("POST /api/ask", s.auth(func(w http.ResponseWriter, r *http.Request, sid string, wd *fleet.World, p authz.Person) {
		in, ok := decode[struct{ Text string }](w, r)
		if !ok {
			return
		}
		if !authz.Allowed(p, authz.RunJobs) {
			_, err := wd.Plan(p, fleet.Spec{})
			fail(w, err)
			return
		}
		st, err := wd.Snapshot(p)
		if err != nil {
			fail(w, err)
			return
		}
		var names []string
		for _, d := range st.Datasets {
			names = append(names, d.Name)
		}
		spec, src, err := s.model.Read(r.Context(), sid, in.Text, names)
		if err != nil {
			fail(w, err)
			return
		}
		plan, err := wd.Plan(p, spec)
		result(w, map[string]any{"plan": plan, "source": src}, err)
	}))
	m.HandleFunc("POST /api/jobs", s.auth(func(w http.ResponseWriter, r *http.Request, _ string, wd *fleet.World, p authz.Person) {
		spec, ok := decode[fleet.Spec](w, r)
		if !ok {
			return
		}
		v, err := wd.Run(p, spec)
		result(w, v, err)
	}))
	m.HandleFunc("POST /api/recover", s.auth(func(w http.ResponseWriter, r *http.Request, _ string, wd *fleet.World, p authz.Person) {
		spec, ok := decode[fleet.Spec](w, r)
		if !ok {
			return
		}
		v, err := wd.Recover(p, spec)
		result(w, v, err)
	}))
	m.HandleFunc("POST /api/alerts/{id}/cordon", s.auth(func(w http.ResponseWriter, r *http.Request, _ string, wd *fleet.World, p authz.Person) {
		result(w, map[string]bool{"ok": true}, wd.Cordon(p, r.PathValue("id")))
	}))
	m.HandleFunc("POST /api/alerts/{id}/update", s.auth(func(w http.ResponseWriter, r *http.Request, sid string, wd *fleet.World, p authz.Person) {
		pg, err := wd.Page(p, r.PathValue("id"))
		if err != nil {
			fail(w, err)
			return
		}
		text, src := s.model.Update(r.Context(), sid, pg)
		reply(w, 200, map[string]any{"text": text, "source": src})
	}))
	return m
}
