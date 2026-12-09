package server

import (
	"context"
	"encoding/json"
	"io/fs"
	"net"
	"net/http"
	"strings"
	"time"

	"pipehard/internal/harden"
)

type server struct {
	model harden.Model
	slots chan struct{}
}

// New builds the handler; a nil model runs the rule fixes only.
func New(model harden.Model, web fs.FS) http.Handler {
	s := &server{model: model, slots: make(chan struct{}, 4)}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"status": "ok", "model": model != nil})
	})
	m.HandleFunc("GET /api/samples", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, 200, map[string]any{"samples": harden.Samples, "attacks": harden.Attacks})
	})
	m.HandleFunc("GET /api/fleet", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, harden.Fleet()) })
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { writeJSON(w, 200, harden.Eval()) })
	m.HandleFunc("POST /api/harden", s.harden)
	m.HandleFunc("POST /api/gate", gate)
	m.HandleFunc("GET /api/attack", attack)
	m.Handle("GET /", http.FileServerFS(web))
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Security-Policy", "default-src 'self'; img-src data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		r.Body = http.MaxBytesReader(w, r.Body, 16<<10)
		m.ServeHTTP(w, r)
	})
}

func writeJSON(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		parts := strings.Split(f, ",")
		return strings.TrimSpace(parts[len(parts)-1])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

func (s *server) harden(w http.ResponseWriter, r *http.Request) {
	var in struct {
		Text  string `json:"text"`
		Rules bool   `json:"rules_only"`
	}
	if err := json.NewDecoder(r.Body).Decode(&in); err != nil || len(in.Text) > 8000 {
		writeJSON(w, 400, map[string]string{"error": "send one workflow or Dockerfile under 8,000 characters"})
		return
	}
	select {
	case s.slots <- struct{}{}:
		defer func() { <-s.slots }()
	default:
		writeJSON(w, 429, map[string]string{"error": "all workers are busy, try again shortly"})
		return
	}
	model := s.model
	if in.Rules {
		model = nil
	}
	ctx, cancel := context.WithTimeout(r.Context(), 90*time.Second)
	defer cancel()
	res, err := harden.Harden(ctx, model, in.Text, visitor(r))
	if err != nil {
		writeJSON(w, 422, map[string]string{"error": err.Error()})
		return
	}
	writeJSON(w, 200, res)
}

func gate(w http.ResponseWriter, r *http.Request) {
	var in struct{ Before, After string }
	if err := json.NewDecoder(r.Body).Decode(&in); err != nil {
		writeJSON(w, 400, map[string]string{"error": "bad request"})
		return
	}
	why := harden.Gate(in.Before, in.After)
	if why == nil {
		why = []string{}
	}
	writeJSON(w, 200, map[string]any{"lands": len(why) == 0, "rejected": why})
}

func attack(w http.ResponseWriter, r *http.Request) {
	for _, a := range harden.Attacks {
		if a.ID == r.URL.Query().Get("id") {
			before, after := a.Apply()
			why := harden.Gate(before, after)
			writeJSON(w, 200, map[string]any{"before": before, "after": after, "lands": len(why) == 0, "rejected": why})
			return
		}
	}
	writeJSON(w, 404, map[string]string{"error": "unknown attack"})
}
