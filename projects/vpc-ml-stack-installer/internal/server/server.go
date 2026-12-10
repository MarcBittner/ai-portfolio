// Package server exposes the checks, the approval-gated install, the controller and the health note over HTTP.
package server

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"io"
	"io/fs"
	"net"
	"net/http"
	"strings"
	"sync"

	"vpcstack/internal/llm"
	"vpcstack/internal/stack"
)

const maxSessions = 300

const system = "You write a short health note for a customer's platform team about their ML serving stack. Use only the facts given and no other numbers. Three short sentences: state of the stack, what happened, what to watch. Cite events as [E1] only if listed."

type Server struct {
	mux      *http.ServeMux
	llm      *llm.Client
	mu       sync.Mutex
	clusters map[string]*stack.Cluster
	order    []string
}

func New(gatewayURL string, static fs.FS) *Server {
	s := &Server{mux: http.NewServeMux(), llm: llm.New(gatewayURL), clusters: map[string]*stack.Cluster{}}
	s.mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	s.mux.HandleFunc("GET /api/samples", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, stack.Samples) })
	s.mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, stack.Eval()) })
	s.mux.HandleFunc("POST /api/check", s.check)
	s.mux.HandleFunc("POST /api/install", s.install)
	s.mux.HandleFunc("POST /api/cluster/{id}/{action}", s.act)
	s.mux.Handle("GET /", http.FileServer(http.FS(static)))
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	writeJSON(w, code, map[string]string{"error": msg})
}

func account(w http.ResponseWriter, raw []byte) (stack.Account, bool) {
	a, err := stack.Parse(raw)
	if err != nil {
		fail(w, 422, err.Error())
		return a, false
	}
	return a, true
}

func (s *Server) check(w http.ResponseWriter, r *http.Request) {
	raw, err := io.ReadAll(http.MaxBytesReader(w, r.Body, 8<<10))
	if err != nil {
		fail(w, 413, "document too large")
		return
	}
	a, ok := account(w, raw)
	if !ok {
		return
	}
	checks := stack.Policy(a)
	fixed := stack.Remediate(a)
	writeJSON(w, 200, map[string]any{
		"checks": checks, "failed": len(stack.Failed(checks)), "hash": stack.Hash(a), "plan": stack.Plan(a),
		"fixed": fixed, "left_after_fixes": len(stack.Failed(stack.Policy(fixed))),
	})
}

type view struct {
	ID      string         `json:"id"`
	Cluster *stack.Cluster `json:"cluster"`
	Health  stack.Health   `json:"health"`
}

func (s *Server) install(w http.ResponseWriter, r *http.Request) {
	var body struct {
		Account  json.RawMessage
		Approver string
		Hash     string
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 12<<10)).Decode(&body) != nil {
		fail(w, 422, "bad JSON")
		return
	}
	a, ok := account(w, body.Account)
	if !ok {
		return
	}
	c, err := stack.Install(a, body.Approver, body.Hash)
	if err != nil {
		fail(w, 409, err.Error())
		return
	}
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.order) >= maxSessions {
		delete(s.clusters, s.order[0])
		s.order = s.order[1:]
	}
	s.clusters[id], s.order = c, append(s.order, id)
	writeJSON(w, 200, view{id, c, c.Health()})
}

func (s *Server) act(w http.ResponseWriter, r *http.Request) {
	id, action := r.PathValue("id"), r.PathValue("action")
	s.mu.Lock()
	c, ok := s.clusters[id]
	if !ok {
		s.mu.Unlock()
		fail(w, 404, "this install expired; install again")
		return
	}
	if action == "note" {
		facts, fallback := c.Facts()
		s.mu.Unlock()
		host, _, _ := net.SplitHostPort(r.RemoteAddr)
		if f := r.Header.Get("x-forwarded-for"); f != "" {
			host = strings.TrimSpace(strings.Split(f, ",")[0])
		}
		writeJSON(w, 200, s.llm.Ask(r.Context(), system, facts, facts, fallback, host, 110))
		return
	}
	defer s.mu.Unlock()
	if action == "reconcile" {
		c.Reconcile()
	} else if err := c.Inject(action); err != nil {
		fail(w, 409, err.Error())
		return
	}
	writeJSON(w, 200, view{id, c, c.Health()})
}
