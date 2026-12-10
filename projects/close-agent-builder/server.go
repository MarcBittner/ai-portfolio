package main

import (
	"crypto/rand"
	_ "embed"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"net/http"
	"sync"
)

//go:embed static/index.html
var page []byte

type Version struct {
	Number int    `json:"number"`
	Agent  Agent  `json:"agent"`
	Tests  string `json:"tests"`
}

type Workspace struct {
	Versions []Version `json:"versions"`
	Live     int       `json:"live"`
	Paused   bool      `json:"paused"`
	Run      *Run      `json:"run"`
	Journal  Journal   `json:"journal"`
	runs     int
}

const (
	maxWorkspaces = 300
	maxVersions   = 20
)

type Server struct {
	mu    sync.Mutex
	rooms map[string]*Workspace
	order []string
}

type request struct {
	Session  string `json:"session"`
	Agent    Agent  `json:"agent"`
	Text     string `json:"text"`
	UseModel bool   `json:"use_model"`
	Crash    bool   `json:"crash"`
	Approver string `json:"approver"`
	Version  int    `json:"version"`
	Paused   bool   `json:"paused"`
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}

func read(w http.ResponseWriter, r *http.Request) (request, bool) {
	var q request
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 16<<10)).Decode(&q) != nil {
		fail(w, 400, "That request could not be read.")
		return q, false
	}
	return q, true
}

func (s *Server) room(id string) (string, *Workspace) {
	if ws, ok := s.rooms[id]; ok {
		return id, ws
	}
	b := make([]byte, 12)
	_, _ = rand.Read(b)
	id = hex.EncodeToString(b)
	ws := &Workspace{Versions: []Version{}, Journal: Journal{Entries: []Entry{}}}
	s.rooms[id] = ws
	s.order = append(s.order, id)
	if len(s.order) > maxWorkspaces {
		delete(s.rooms, s.order[0])
		s.order = s.order[1:]
	}
	return id, ws
}

// act runs fn on an existing workspace under the lock and returns its new state.
func (s *Server) act(fn func(*Workspace, request) (int, error)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		q, ok := read(w, r)
		if !ok {
			return
		}
		s.mu.Lock()
		defer s.mu.Unlock()
		ws, found := s.rooms[q.Session]
		if !found {
			fail(w, 404, "This workspace has expired. Publish the agent again.")
			return
		}
		if code, err := fn(ws, q); err != nil {
			reply(w, code, map[string]any{"error": err.Error(), "session": q.Session, "workspace": ws})
			return
		}
		reply(w, 200, map[string]any{"session": q.Session, "workspace": ws})
	}
}

func (s *Server) Handler() http.Handler {
	m := http.NewServeMux()
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		_, _ = w.Write(page)
	})
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/catalog", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"blocks": Blocks, "books": september()})
	})
	m.HandleFunc("POST /api/draft", func(w http.ResponseWriter, r *http.Request) {
		q, ok := read(w, r)
		if !ok {
			return
		}
		if len(q.Text) < 5 || len(q.Text) > 500 {
			fail(w, 422, "Describe the job in 5 to 500 characters.")
			return
		}
		reply(w, 200, MakeDraft(r.Context(), q.Text, r.Header.Get("x-forwarded-for"), q.UseModel))
	})
	m.HandleFunc("POST /api/validate", func(w http.ResponseWriter, r *http.Request) {
		if q, ok := read(w, r); ok {
			reply(w, 200, map[string]any{"problems": Validate(q.Agent)})
		}
	})
	m.HandleFunc("POST /api/test", func(w http.ResponseWriter, r *http.Request) {
		if q, ok := read(w, r); ok {
			reply(w, 200, RunSuite(q.Agent))
		}
	})
	m.HandleFunc("POST /api/publish", func(w http.ResponseWriter, r *http.Request) {
		q, ok := read(w, r)
		if !ok {
			return
		}
		rep := RunSuite(q.Agent)
		if !rep.OK {
			reply(w, 409, map[string]any{"error": "Not published: a test failed.", "report": rep})
			return
		}
		s.mu.Lock()
		defer s.mu.Unlock()
		id, ws := s.room(q.Session)
		if len(ws.Versions) >= maxVersions {
			fail(w, 409, "This workspace has reached its version limit. Reload the page.")
			return
		}
		n := len(ws.Versions) + 1
		ws.Versions = append(ws.Versions, Version{n, q.Agent, fmt.Sprintf("%d passed, %d not covered", rep.Passed, rep.Skipped)})
		ws.Live = n
		reply(w, 200, map[string]any{"session": id, "workspace": ws, "report": rep})
	})
	m.HandleFunc("POST /api/run", s.act(func(ws *Workspace, q request) (int, error) {
		if ws.Paused {
			return 409, fmt.Errorf("the agent is paused")
		}
		if ws.Live < 1 {
			return 409, fmt.Errorf("publish a version first")
		}
		if ws.Run != nil && ws.Run.Status != "done" {
			ws.Run.log("Abandoned: a new run was started")
		}
		ws.runs++
		ws.Run = NewRun(fmt.Sprintf("sep-%d", ws.runs), ws.Live, ws.Versions[ws.Live-1].Agent, september(), q.Crash)
		ws.Run.Advance(&ws.Journal)
		return 200, nil
	}))
	m.HandleFunc("POST /api/approve", s.act(func(ws *Workspace, q request) (int, error) {
		if ws.Paused {
			return 409, fmt.Errorf("the agent is paused")
		}
		if ws.Run == nil {
			return 409, errNotWaiting
		}
		if err := ws.Run.Approve(q.Approver, &ws.Journal); err != nil {
			return 409, err
		}
		return 200, nil
	}))
	m.HandleFunc("POST /api/resume", s.act(func(ws *Workspace, _ request) (int, error) {
		if ws.Paused {
			return 409, fmt.Errorf("the agent is paused")
		}
		if ws.Run == nil {
			return 409, errNotCrashed
		}
		if err := ws.Run.Resume(&ws.Journal); err != nil {
			return 409, err
		}
		return 200, nil
	}))
	m.HandleFunc("POST /api/manage", s.act(func(ws *Workspace, q request) (int, error) {
		if q.Version != 0 {
			if q.Version < 1 || q.Version > len(ws.Versions) {
				return 404, fmt.Errorf("no such version")
			}
			ws.Live = q.Version
			return 200, nil
		}
		ws.Paused = q.Paused
		return 200, nil
	}))
	return m
}
