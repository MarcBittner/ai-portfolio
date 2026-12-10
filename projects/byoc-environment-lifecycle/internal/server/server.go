// Package server exposes the intake, the approval-gated lifecycle, the model-written notes and the eval over HTTP.
package server

import (
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"io/fs"
	"net"
	"net/http"
	"strings"
	"sync"

	"envlife/internal/env"
	"envlife/internal/eval"
	"envlife/internal/fleet"
	"envlife/internal/llm"
)

const maxSessions = 300

var system = map[string]string{
	"security": "You write to a customer's security team. Use only the facts given and no other numbers. Three short sentences: what we will build, how it is guarded, what we need from them.",
	"rca":      "You write a short blameless root-cause note for a customer. Use only the facts given and no other numbers. Three short sentences: what happened, why, what changes.",
}

type Sample struct {
	ID    string `json:"id"`
	Title string `json:"title"`
	Notes string `json:"notes"`
}

var Samples = []Sample{
	{"bank", "A bank: dedicated, in their AWS account", "Discovery call with a retail bank. They want a dedicated deployment in their own AWS account in us-east-1. They are in PCI scope. Peak is about 4,000 requests per second. We need PrivateLink so nothing crosses the internet. Their security team wants to export audit logs to their SIEM. We need a weekly cost report split by business unit."},
	{"health", "A hospital group: the request breaks the rules", "A hospital group wants BYOC on GCP in us-central1. Patient data must stay in the EU. HIPAA applies. Peak is 900 requests per second. Give your engineers permanent admin so support is fast."},
	{"retail", "A retailer: shared platform", "The shared SaaS is fine for us. We run on AWS in us-west-2 and expect about 300 requests per second. We need SAML single sign-on."},
}

type Server struct {
	mux   *http.ServeMux
	llm   *llm.Client
	mu    sync.Mutex
	envs  map[string]*fleet.Environment
	order []string
	eval  eval.Report
}

func New(gatewayURL string, static fs.FS) *Server {
	s := &Server{mux: http.NewServeMux(), llm: llm.New(gatewayURL), envs: map[string]*fleet.Environment{}, eval: eval.Run()}
	s.mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, map[string]string{"status": "ok"}) })
	s.mux.HandleFunc("GET /api/samples", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, Samples) })
	s.mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, 200, s.eval) })
	s.mux.HandleFunc("POST /api/plan", s.plan)
	s.mux.HandleFunc("POST /api/env/{id}/{action}", s.act)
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

type view struct {
	ID       string             `json:"id"`
	Env      *fleet.Environment `json:"env"`
	Commands []string           `json:"commands"`
}

func viewOf(id string, e *fleet.Environment) view {
	v := view{ID: id, Env: e, Commands: []string{}}
	for _, m := range e.Plan.Modules {
		v.Commands = append(v.Commands, env.Command(m))
	}
	return v
}

func (s *Server) plan(w http.ResponseWriter, r *http.Request) {
	var body struct{ Notes string }
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10)).Decode(&body) != nil || strings.TrimSpace(body.Notes) == "" {
		fail(w, 422, "send {\"notes\": \"...\"}, at most 8 KB")
		return
	}
	b := make([]byte, 8)
	_, _ = rand.Read(b)
	id := hex.EncodeToString(b)
	e := fleet.New(body.Notes)
	s.mu.Lock()
	defer s.mu.Unlock()
	if len(s.order) >= maxSessions {
		delete(s.envs, s.order[0])
		s.order = s.order[1:]
	}
	s.envs[id], s.order = e, append(s.order, id)
	writeJSON(w, 200, viewOf(id, e))
}

func (s *Server) act(w http.ResponseWriter, r *http.Request) {
	var body struct {
		Approver, Hash, Confirm, Kind string
		Fault                         bool
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&body) != nil {
		fail(w, 422, "bad JSON")
		return
	}
	id, action := r.PathValue("id"), r.PathValue("action")
	s.mu.Lock()
	e, ok := s.envs[id]
	if !ok {
		s.mu.Unlock()
		fail(w, 404, "this environment expired; build the plan again")
		return
	}
	if action == "note" {
		facts, fallback, has := e.Facts(body.Kind)
		s.mu.Unlock()
		if !has {
			fail(w, 409, "there is no incident to write up")
			return
		}
		host, _, _ := net.SplitHostPort(r.RemoteAddr)
		if f := r.Header.Get("x-forwarded-for"); f != "" {
			host = strings.TrimSpace(strings.Split(f, ",")[0])
		}
		writeJSON(w, 200, s.llm.Ask(r.Context(), system[body.Kind], facts, facts, fallback, host, 110))
		return
	}
	defer s.mu.Unlock()
	var err error
	switch action {
	case "provision":
		err = e.Provision(body.Approver, body.Hash)
	case "upgrade":
		err = e.Upgrade(body.Approver, body.Fault)
	case "decommission":
		err = e.Decommission(body.Approver, body.Confirm)
	default:
		fail(w, 404, "unknown action")
		return
	}
	if err != nil {
		fail(w, 409, err.Error())
		return
	}
	writeJSON(w, 200, viewOf(id, e))
}
