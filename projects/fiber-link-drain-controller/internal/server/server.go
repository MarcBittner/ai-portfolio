// Package server exposes the scenarios, the audit trail check and the model-written incident note.
package server

import (
	"context"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"strings"
	"sync"
	"time"

	"linkdrain/internal/ctl"
	"linkdrain/internal/llm"
	"linkdrain/internal/sim"
)

const system = "You write the incident note an on-call network engineer reads. Use only the facts given. Three short sentences: what degraded, what the controller did and why, what a person should check next. Cite events like [E2]. Never state a number that is not in the facts."

type handler struct {
	model *llm.Client
	mu    sync.Mutex
	notes map[string]llm.Answer
}

func New(gateway string, static fs.FS) http.Handler {
	h := &handler{model: llm.New(gateway), notes: map[string]llm.Answer{}}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) {
		write(w, 200, map[string]any{"status": "ok", "gateway": h.model != nil, "scenarios": len(sim.Scenarios())})
	})
	m.HandleFunc("GET /api/scenarios", func(w http.ResponseWriter, _ *http.Request) { write(w, 200, sim.Scenarios()) })
	m.HandleFunc("GET /api/run", func(w http.ResponseWriter, r *http.Request) {
		s, ok := sim.Find(r.URL.Query().Get("id"))
		if !ok {
			write(w, 404, map[string]string{"error": "unknown scenario"})
			return
		}
		write(w, 200, sim.Simulate(s))
	})
	m.HandleFunc("GET /api/tamper", h.tamper)
	m.HandleFunc("GET /api/eval", func(w http.ResponseWriter, _ *http.Request) { write(w, 200, sim.Eval()) })
	m.HandleFunc("POST /api/note", h.note)
	if static != nil {
		m.Handle("GET /", http.FileServerFS(static))
	}
	return m
}

// tamper rewrites one record of a copy of the trail and reports where verification breaks.
func (h *handler) tamper(w http.ResponseWriter, r *http.Request) {
	s, ok := sim.Find(r.URL.Query().Get("id"))
	if !ok {
		write(w, 404, map[string]string{"error": "unknown scenario"})
		return
	}
	events := sim.Simulate(s).Audit
	i := min(1, len(events)-1)
	original := events[i].Reason
	events[i].Reason = "Drain approved by on-call"
	bad := ctl.VerifyChain(events)
	write(w, 200, map[string]any{"edited": events[i].ID, "was": original, "now": events[i].Reason, "detected": bad == i})
}

// Facts is the only material the model may draw on, and what its reply is checked against.
func Facts(run sim.Run) string {
	var b strings.Builder
	fmt.Fprintf(&b, "Scenario: %s\nLink in focus: %s\n", run.Scenario.Story, run.Scenario.Focus)
	for _, e := range run.Audit {
		fmt.Fprintf(&b, "[%s] probe round %d, %s, %s: %s\n", e.ID, e.Tick, e.Link, e.Action, e.Reason)
	}
	return b.String()
}

// Template is the note shown when no model reply passes.
func Template(run sim.Run) string {
	var parts []string
	for _, e := range run.Audit {
		if e.Link == run.Scenario.Focus && (e.Action == "drain" || e.Action == "page" || e.Action == "dismiss" || e.Action == "redrain" || e.Action == "restore" || e.Action == "recover") {
			parts = append(parts, fmt.Sprintf("Round %d, %s %s: %s. [%s]", e.Tick, e.Link, e.Action, strings.TrimSuffix(e.Reason, "."), e.ID))
		}
	}
	return strings.Join(parts, "\n")
}

func (h *handler) note(w http.ResponseWriter, r *http.Request) {
	s, ok := sim.Find(r.URL.Query().Get("id"))
	if !ok {
		write(w, 404, map[string]string{"error": "unknown scenario"})
		return
	}
	h.mu.Lock()
	cached, hit := h.notes[s.ID]
	h.mu.Unlock()
	if hit {
		write(w, 200, cached)
		return
	}
	run := sim.Simulate(s)
	facts := Facts(run)
	ctx, cancel := context.WithTimeout(r.Context(), 85*time.Second)
	defer cancel()
	prompt := facts + "\nWrite the note now. End every sentence with the event it rests on, in square brackets, like " + "[" + run.Audit[len(run.Audit)-1].ID + "]."
	a := h.model.Ask(ctx, system, prompt, facts, Template(run), r.Header.Get("x-forwarded-for"), 160)
	if a.Source == "model" {
		h.mu.Lock()
		h.notes[s.ID] = a
		h.mu.Unlock()
	}
	write(w, 200, a)
}

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}
