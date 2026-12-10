// Package server is the HTTP face of the meter.
package server

import (
	"encoding/json"
	"net"
	"net/http"
	"net/netip"
	"strconv"
	"strings"
	"sync"

	"tollmeter/internal/toll"
)

const maxSessions = 300

type session struct {
	mu      sync.Mutex
	reg     []toll.Crawler
	ledger  *toll.Ledger
	pending map[string]toll.Proposal
}

type server struct {
	mu       sync.Mutex
	sessions map[string]*session
	model    *toll.Model
	burst    chan struct{}
}

func fresh() *session {
	return &session{reg: toll.Registry(), ledger: toll.NewLedger(500), pending: map[string]toll.Proposal{}}
}

func (s *server) session(id string) *session {
	if len(id) > 64 {
		id = id[:64]
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	if x := s.sessions[id]; x != nil {
		return x
	}
	if len(s.sessions) >= maxSessions {
		s.sessions = map[string]*session{}
	}
	x := fresh()
	s.sessions[id] = x
	return x
}

type body struct {
	Session string `json:"session"`
	toll.Request
}

func reply(w http.ResponseWriter, status int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(status)
	json.NewEncoder(w).Encode(v)
}

func read(w http.ResponseWriter, r *http.Request) (body, bool) {
	var b body
	if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 4096)).Decode(&b); err != nil || len(b.UserAgent) > 300 || len(b.Path) > 200 || len(b.ID) > 80 {
		reply(w, 400, map[string]string{"error": "bad request"})
		return b, false
	}
	return b, true
}

// The reverse proxy appends the real peer, so only the last forwarded address is trusted.
func clientIP(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		parts := strings.Split(f, ",")
		return strings.TrimSpace(parts[len(parts)-1])
	}
	host, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return host
}

func New(model *toll.Model, page []byte) http.Handler {
	s := &server{sessions: map[string]*session{}, model: model, burst: make(chan struct{}, 2)}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /{$}", func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("content-type", "text/html; charset=utf-8")
		w.Write(page)
	})
	m.HandleFunc("GET /api/config", func(w http.ResponseWriter, _ *http.Request) {
		reply(w, 200, map[string]any{"rates": toll.Rates, "crawlers": toll.Registry()})
	})
	// The same gate on real headers, for curl.
	edge := fresh()
	m.HandleFunc("GET /site/{path...}", func(w http.ResponseWriter, r *http.Request) {
		d := toll.Handle(edge.reg, edge.ledger, toll.Request{ID: r.Header.Get("x-request-id"), Path: "/" + r.PathValue("path"), UserAgent: r.UserAgent(), IP: clientIP(r)})
		if d.Price > 0 {
			w.Header().Set("x-price-micro-usd", strconv.FormatInt(d.Price, 10))
		}
		reply(w, d.Status, d)
	})
	m.HandleFunc("POST /api/request", func(w http.ResponseWriter, r *http.Request) {
		b, ok := read(w, r)
		if !ok {
			return
		}
		x := s.session(b.Session)
		x.mu.Lock()
		defer x.mu.Unlock()
		d := toll.Handle(x.reg, x.ledger, b.Request)
		reply(w, 200, map[string]any{"decision": d, "statement": x.ledger.Statement(20)})
	})
	m.HandleFunc("POST /api/classify", func(w http.ResponseWriter, r *http.Request) {
		b, ok := read(w, r)
		if !ok {
			return
		}
		p := toll.Classify(r.Context(), s.model, b.UserAgent, clientIP(r))
		x := s.session(b.Session)
		x.mu.Lock()
		defer x.mu.Unlock()
		if len(x.pending) < 20 {
			x.pending[b.UserAgent] = p
		}
		reply(w, 200, p)
	})
	// Approval uses the stored proposal, never a purpose sent by the browser.
	m.HandleFunc("POST /api/approve", func(w http.ResponseWriter, r *http.Request) {
		b, ok := read(w, r)
		if !ok {
			return
		}
		x := s.session(b.Session)
		x.mu.Lock()
		defer x.mu.Unlock()
		p, found := x.pending[b.UserAgent]
		ip, err := netip.ParseAddr(b.IP)
		if !found || err != nil || p.Token == "" || p.Purpose == toll.NotAI {
			reply(w, 409, map[string]string{"error": "there is no approvable proposal for this user agent"})
			return
		}
		delete(x.pending, b.UserAgent)
		x.reg = append(x.reg, toll.Crawler{Token: p.Token, Purpose: p.Purpose, Range: netip.PrefixFrom(ip, ip.BitLen()), Agreement: true})
		reply(w, 200, x.reg[len(x.reg)-1])
	})
	m.HandleFunc("POST /api/reset", func(w http.ResponseWriter, r *http.Request) {
		b, ok := read(w, r)
		if !ok {
			return
		}
		s.mu.Lock()
		delete(s.sessions, b.Session)
		s.mu.Unlock()
		reply(w, 200, map[string]bool{"ok": true})
	})
	m.HandleFunc("POST /api/burst", func(w http.ResponseWriter, _ *http.Request) {
		select {
		case s.burst <- struct{}{}:
			defer func() { <-s.burst }()
			reply(w, 200, toll.RunBurst(8000, 32, 7))
		default:
			reply(w, 429, map[string]string{"error": "a burst is already running, try again in a moment"})
		}
	})
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { reply(w, 200, toll.Eval()) })
	return m
}
