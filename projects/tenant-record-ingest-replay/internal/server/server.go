// Package server exposes the demo. Each visitor gets an isolated in-memory pipeline.
package server

import (
	"encoding/json"
	"fmt"
	"net/http"
	"strconv"
	"sync"

	"recordingest/internal/ingest"
	"recordingest/internal/mapper"
	"recordingest/internal/sched"
)

const maxSessions = 100

type session struct {
	p       *ingest.Pipeline
	pending map[string]mapper.Proposal
}

type Server struct {
	model    *mapper.Model
	mu       sync.Mutex
	sessions map[string]*session
	order    []string
}

func New(model *mapper.Model, page []byte) http.Handler {
	s := &Server{model: model, sessions: map[string]*session{}}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"status": "ok", "model_gateway": model != nil})
	})
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		w.Write(page)
	})
	m.HandleFunc("GET /api/traffic", s.traffic)
	m.HandleFunc("GET /api/state", s.with(func(w http.ResponseWriter, _ *http.Request, x *session, _ string) { reply(w, 200, state(x.p)) }))
	m.HandleFunc("POST /api/propose", s.propose)
	m.HandleFunc("POST /api/approve", s.with(s.approve))
	m.HandleFunc("POST /api/resend", s.with(func(w http.ResponseWriter, _ *http.Request, x *session, _ string) {
		before, dup := x.p.Checksum(), x.p.Duplicates
		if len(x.p.Log) > 20000 {
			fail(w, 409, "the log is full for this demo; press Start over")
			return
		}
		for _, r := range ingest.Sample() {
			x.p.Receive(r)
		}
		reply(w, 200, map[string]any{"sent": len(ingest.Sample()), "skipped": x.p.Duplicates - dup, "before": before, "after": x.p.Checksum(), "state": state(x.p)})
	}))
	m.HandleFunc("POST /api/replay", s.with(func(w http.ResponseWriter, _ *http.Request, x *session, _ string) {
		q := ingest.Replay(x.p.Log)
		reply(w, 200, map[string]any{"entries": len(x.p.Log), "live": x.p.Checksum(), "rebuilt": q.Checksum(),
			"match": q.Checksum() == x.p.Checksum() && len(q.Quarantine) == len(x.p.Quarantine), "accepted": len(q.Accepted), "quarantined": len(q.Quarantine)})
	}))
	m.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		x := s.get(visitor(r))
		*x = *fresh()
		reply(w, 200, state(x.p))
	})
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, mapper.Eval()) })
	return m
}

func fresh() *session {
	p := ingest.New()
	for _, r := range ingest.Sample() {
		p.Receive(r)
	}
	return &session{p, map[string]mapper.Proposal{}}
}

func visitor(r *http.Request) string {
	v := r.Header.Get("x-session")
	if len(v) > 40 {
		v = v[:40]
	}
	return v
}

// get must be called with the lock held.
func (s *Server) get(id string) *session {
	if x := s.sessions[id]; x != nil {
		return x
	}
	if len(s.order) >= maxSessions {
		delete(s.sessions, s.order[0])
		s.order = s.order[1:]
	}
	x := fresh()
	s.sessions[id], s.order = x, append(s.order, id)
	return x
}

func (s *Server) with(h func(http.ResponseWriter, *http.Request, *session, string)) http.HandlerFunc {
	return func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		id := visitor(r)
		h(w, r, s.get(id), id)
	}
}

func state(p *ingest.Pipeline) map[string]any {
	from := len(p.Log) - 6
	if from < 0 {
		from = 0
	}
	return map[string]any{"received": len(p.Accepted) + len(p.Quarantine) + p.Duplicates, "accepted": len(p.Accepted),
		"quarantined": len(p.Quarantine), "duplicates": p.Duplicates, "checksum": p.Checksum(), "groups": p.Groups(),
		"log_entries": len(p.Log), "log_tail": p.Log[from:]}
}

func (s *Server) traffic(w http.ResponseWriter, r *http.Request) {
	policy := r.URL.Query().Get("policy")
	if policy != "fair" {
		policy = "shared"
	}
	limit, _ := strconv.Atoi(r.URL.Query().Get("cap"))
	reply(w, 200, sched.Run(policy, limit, sched.Tenants))
}

type ask struct {
	Group string `json:"group"`
	Mode  string `json:"mode"`
}

func find(p *ingest.Pipeline, id string) (ingest.Group, bool) {
	for _, g := range p.Groups() {
		if g.ID == id && g.Mapping {
			return g, true
		}
	}
	return ingest.Group{}, false
}

func decode(r *http.Request) (a ask) {
	_ = json.NewDecoder(http.MaxBytesReader(nil, r.Body, 4096)).Decode(&a)
	return
}

// propose releases the lock while the model runs so one slow call does not stall other visitors.
func (s *Server) propose(w http.ResponseWriter, r *http.Request) {
	a, id := decode(r), visitor(r)
	s.mu.Lock()
	g, ok := find(s.get(id).p, a.Group)
	s.mu.Unlock()
	if !ok {
		fail(w, 404, "that group is no longer in quarantine")
		return
	}
	var p mapper.Proposal
	var err error
	switch a.Mode {
	case "wrong":
		p = mapper.Proposal{Rule: ingest.Rule{Tenant: g.Tenant, Code: g.Code, Unit: g.Unit, LOINC: "2345-7", Factor: 1}, By: "hand-written wrong rule", Reason: "Treat it as glucose and copy the number across unchanged."}
		if t, e := mapper.Table(g); e == nil && t.Rule.Factor != 1 {
			p.Rule.LOINC, p.Reason = t.Rule.LOINC, "Right test, but copy the number across without converting the unit."
		}
	case "table":
		p, err = mapper.Table(g)
	default:
		p, err = s.model.Propose(r.Context(), g, id)
		if err != nil {
			why := err.Error()
			p, err = mapper.Table(g)
			p.Note = "No model answer (" + why + "), so the synonym table was used."
			if err != nil {
				err = fmt.Errorf("No model answer (%s), and %w", why, err)
			}
		}
	}
	if err != nil {
		fail(w, 422, err.Error())
		return
	}
	v := mapper.Verify(p.Rule, g)
	s.mu.Lock()
	s.get(id).pending[g.ID] = p
	s.mu.Unlock()
	reply(w, 200, map[string]any{"proposal": p, "verdict": v})
}

// approve verifies again server side: the page cannot approve a rule that failed.
func (s *Server) approve(w http.ResponseWriter, r *http.Request, x *session, _ string) {
	a := decode(r)
	g, ok := find(x.p, a.Group)
	p, has := x.pending[a.Group]
	if !ok || !has {
		fail(w, 404, "ask for a proposal first")
		return
	}
	if !mapper.Verify(p.Rule, g).OK {
		fail(w, 409, "refused: this rule failed a check")
		return
	}
	released, still := x.p.Approve(p.Rule, "reviewer, proposed by "+p.By)
	delete(x.pending, a.Group)
	reply(w, 200, map[string]any{"released": released, "still_held": still, "state": state(x.p)})
}

func reply(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	reply(w, code, map[string]string{"error": msg})
}
