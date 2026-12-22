package main

import (
	"embed"
	"encoding/json"
	"errors"
	"fmt"
	"io/fs"
	"net/http"
	"slices"
	"strings"
	"sync"
)

//go:embed static
var static embed.FS

const maxTickets = 40

type Server struct {
	agent *Agent
	mu    sync.Mutex
	runs  map[string]*Run
	queue []Ticket
	log   []Event
	extra []Case
	stats struct {
		Worked    int `json:"worked"`
		Approved  int `json:"approved"`
		Rejected  int `json:"rejected"`
		Edited    int `json:"edited"`
		Escalated int `json:"escalated"`
	}
}

func NewServer(a *Agent) *Server {
	s := &Server{agent: a}
	s.reset()
	return s
}

func (s *Server) reset() {
	s.runs, s.queue, s.log, s.extra = map[string]*Run{}, slices.Clone(seeds), nil, nil
	s.stats.Worked, s.stats.Approved, s.stats.Rejected, s.stats.Edited, s.stats.Escalated = 0, 0, 0, 0, 0
}

func send(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, err error) {
	send(w, code, map[string]string{"error": err.Error()})
}

func read(w http.ResponseWriter, r *http.Request, v any) bool {
	// Requiring JSON keeps cross-site form posts out.
	if !strings.HasPrefix(r.Header.Get("content-type"), "application/json") {
		fail(w, 415, errors.New("send application/json"))
		return false
	}
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 8<<10)).Decode(v); err != nil {
		fail(w, 400, errors.New("unreadable JSON"))
		return false
	}
	return true
}

func (s *Server) find(id string) (Ticket, bool) {
	i := slices.IndexFunc(s.queue, func(t Ticket) bool { return t.ID == id })
	if i < 0 {
		return Ticket{}, false
	}
	return s.queue[i], true
}

func (s *Server) Handler() http.Handler {
	mux := http.NewServeMux()
	sub, _ := fs.Sub(static, "static")
	mux.Handle("GET /", http.FileServerFS(sub))
	mux.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { send(w, 200, map[string]string{"status": "ok"}) })
	mux.HandleFunc("GET /api/state", func(w http.ResponseWriter, _ *http.Request) {
		s.mu.Lock()
		defer s.mu.Unlock()
		send(w, 200, map[string]any{"tickets": s.queue, "runs": s.runs, "audit": s.log, "stats": s.stats})
	})
	mux.HandleFunc("POST /api/tickets", func(w http.ResponseWriter, r *http.Request) {
		var t Ticket
		if !read(w, r, &t) {
			return
		}
		t.Subject, t.Body, t.TxHash = strings.TrimSpace(t.Subject), strings.TrimSpace(t.Body), strings.TrimSpace(t.TxHash)
		if t.Subject == "" || len(t.Subject)+len(t.Body) > 1000 || len(t.TxHash) > 80 {
			fail(w, 400, errors.New("subject is required; keep the ticket under 1000 characters"))
			return
		}
		s.mu.Lock()
		defer s.mu.Unlock()
		if len(s.queue) >= maxTickets {
			fail(w, 429, errors.New("queue is full; press Reset"))
			return
		}
		t.ID = fmt.Sprintf("T-%d", 101+len(s.queue))
		t.Subject, t.Body = redact(t.Subject), redact(t.Body)
		s.queue = append(s.queue, t)
		send(w, 201, t)
	})
	mux.HandleFunc("POST /api/tickets/{id}/run", func(w http.ResponseWriter, r *http.Request) {
		var o struct{ Outage bool }
		if !read(w, r, &o) {
			return
		}
		s.mu.Lock()
		t, ok := s.find(r.PathValue("id"))
		prior := s.runs[t.ID]
		s.mu.Unlock()
		if !ok {
			fail(w, 404, errors.New("no such ticket"))
			return
		}
		if prior != nil && (prior.State == "sent" || prior.State == "rejected") {
			fail(w, 409, errors.New("already decided; press Reset to replay"))
			return
		}
		run := s.agent.Work(r.Context(), t, Opts{Outage: o.Outage})
		s.mu.Lock()
		defer s.mu.Unlock()
		if p := s.runs[t.ID]; p != nil && (p.State == "sent" || p.State == "rejected") {
			fail(w, 409, errors.New("already decided"))
			return
		}
		s.runs[t.ID] = &run
		s.stats.Worked++
		if run.State == "escalated" {
			s.stats.Escalated++
		}
		for _, c := range run.Calls {
			s.log = chain(s.log, "agent", t.ID, fmt.Sprintf("called %s (%d attempt(s), ok=%t)", c.Tool, c.Attempts, c.Error == ""))
		}
		s.log = chain(s.log, "agent", t.ID, run.State+": "+run.Draft.Action)
		send(w, 200, run)
	})
	mux.HandleFunc("POST /api/tickets/{id}/decision", func(w http.ResponseWriter, r *http.Request) {
		var d struct {
			Approve                       bool
			Reviewer, Reply, Reason, Want string
		}
		if !read(w, r, &d) {
			return
		}
		s.mu.Lock()
		defer s.mu.Unlock()
		run := s.runs[r.PathValue("id")]
		if run == nil || run.State != "awaiting_approval" {
			fail(w, 409, errors.New("nothing is waiting for approval on this ticket"))
			return
		}
		if d.Reviewer != "agent_lead" && d.Reviewer != "ops_lead" {
			fail(w, 403, errors.New("unknown reviewer role"))
			return
		}
		if run.Draft.Action == "lead_approval_credit" && d.Reviewer != "ops_lead" {
			s.log = chain(s.log, d.Reviewer, run.Ticket.ID, "refused: credit approval needs the operations lead")
			fail(w, 403, errors.New("only the operations lead can approve a credit"))
			return
		}
		if !d.Approve {
			if d.Reason == "" || len(d.Reason) > 300 {
				fail(w, 400, errors.New("say why (under 300 characters); it becomes an eval case"))
				return
			}
			if d.Want == "" {
				d.Want = "escalate_human"
			}
			run.State = "rejected"
			s.stats.Rejected++
			cites := ""
			if len(run.Draft.Citations) > 0 {
				cites = run.Draft.Citations[0]
			}
			s.extra = append(s.extra, Case{Name: run.Ticket.ID + ": " + d.Reason, Ticket: run.Ticket, Category: run.Triage.Category, Action: d.Want, Cites: cites, FromUser: true})
			s.log = chain(s.log, d.Reviewer, run.Ticket.ID, "rejected: "+d.Reason)
			send(w, 200, run)
			return
		}
		if text := strings.TrimSpace(d.Reply); text != "" && text != run.Draft.Reply {
			if bad := checkReply(text); bad != "" {
				fail(w, 422, errors.New("edit blocked: "+bad))
				return
			}
			run.Draft.Reply = text
			s.stats.Edited++
		}
		run.State = "sent"
		s.stats.Approved++
		s.log = chain(s.log, d.Reviewer, run.Ticket.ID, "approved; reply handed to the help desk (simulated)")
		send(w, 200, run)
	})
	mux.HandleFunc("GET /api/evals", func(w http.ResponseWriter, r *http.Request) {
		s.mu.Lock()
		cases := append(goldenCases(), s.extra...)
		s.mu.Unlock()
		res, ok := evaluate(r.Context(), s.agent, cases)
		send(w, 200, map[string]any{"release": map[bool]string{true: "pass", false: "blocked"}[ok], "results": res})
	})
	mux.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		var v struct{}
		if !read(w, r, &v) {
			return
		}
		s.mu.Lock()
		defer s.mu.Unlock()
		s.reset()
		send(w, 200, map[string]bool{"reset": true})
	})
	return mux
}
