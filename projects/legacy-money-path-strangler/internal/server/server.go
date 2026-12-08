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

	"strangler/internal/eval"
	"strangler/internal/llm"
	"strangler/internal/model"
	"strangler/internal/plan"
	"strangler/internal/replay"
	"strangler/internal/review"
)

type Server struct {
	mux     *http.ServeMux
	llm     *llm.Client
	mu      sync.Mutex
	used    map[string][]time.Time
	answers map[string]llm.Answer
	hourly  int
}

func New(gatewayURL string, static fs.FS) *Server {
	s := &Server{mux: http.NewServeMux(), llm: llm.New(gatewayURL), used: map[string][]time.Time{}, answers: map[string]llm.Answer{}, hourly: 12}
	for _, p := range []string{"GET /health", "GET /healthz"} {
		s.mux.HandleFunc(p, func(w http.ResponseWriter, r *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	}
	s.mux.HandleFunc("GET /api/replay", s.replay)
	s.mux.HandleFunc("POST /api/pay", s.pay)
	s.mux.HandleFunc("GET /api/plan", s.plan)
	s.mux.HandleFunc("POST /api/plan/note", s.planNote)
	s.mux.HandleFunc("GET /api/samples", s.samples)
	s.mux.HandleFunc("POST /api/review", s.review)
	s.mux.HandleFunc("GET /api/eval", func(w http.ResponseWriter, r *http.Request) { write(w, 200, eval.Run()) })
	s.mux.Handle("/", http.FileServer(http.FS(static)))
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("X-Forwarded-For"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	return r.RemoteAddr
}

func (s *Server) allow(v string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	cut := time.Now().Add(-time.Hour)
	var keep []time.Time
	for _, t := range s.used[v] {
		if t.After(cut) {
			keep = append(keep, t)
		}
	}
	if len(keep) >= s.hourly {
		s.used[v] = keep
		return false
	}
	s.used[v] = append(keep, time.Now())
	return true
}

func (s *Server) ask(ctx context.Context, v, key, system, prompt, facts string, ids []string, must []string, fallback string, max int) llm.Answer {
	s.mu.Lock()
	if a, ok := s.answers[key]; ok {
		s.mu.Unlock()
		return a
	}
	s.mu.Unlock()
	if v != "prewarm" && !s.allow(v) {
		return llm.Answer{Text: fallback, Source: "template", Tier: "offline", Label: "deterministic template (hourly model allowance used)"}
	}
	ctx, cancel := context.WithTimeout(ctx, 100*time.Second)
	defer cancel()
	a := s.llm.Ask(ctx, system, prompt, facts, ids, fallback, v, max)
	if a.Source == "model" {
		for _, m := range must {
			if !strings.Contains(a.Text, m) {
				return llm.Answer{Text: fallback, Source: "template", Tier: "offline", Label: "deterministic template (model reply rejected: it does not name " + m + ")"}
			}
		}
	}
	if a.Source == "model" {
		s.mu.Lock()
		s.answers[key] = a
		s.mu.Unlock()
	}
	return a
}

func (s *Server) replay(w http.ResponseWriter, r *http.Request) {
	rs := replay.Run()
	write(w, 200, map[string]any{"results": rs, "summary": replay.Summarize(rs)})
}

type payReq struct {
	Mode  string `json:"mode"`
	Sends int    `json:"sends"`
}

func (s *Server) pay(w http.ResponseWriter, r *http.Request) {
	var req payReq
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<12)).Decode(&req)
	if req.Mode != "legacy" && req.Mode != "shadow" && req.Mode != "modern" {
		req.Mode = "legacy"
	}
	o := model.Order{Ref: "BK-7731", Key: "idem-7731", Currency: "USD", Lines: []model.Line{{Name: "cash co-pay", Price: "250.00", Qty: 1}}}
	write(w, 200, replay.PayThrough(req.Mode, o, req.Sends))
}

func (s *Server) plan(w http.ResponseWriter, r *http.Request) {
	sl, _ := plan.Order(plan.Inventory())
	write(w, 200, map[string]any{"inventory": plan.Inventory(), "slices": sl})
}

const sysPlan = "You write a sequencing note for an engineering lead. Reply in exactly two sentences. Every sentence must contain a slice id in square brackets such as [S1]. Use only the facts given; never write a number that is not in the facts."

func (s *Server) planNote(w http.ResponseWriter, r *http.Request) {
	write(w, 200, s.planAnswer(r.Context(), visitor(r)))
}

func (s *Server) planAnswer(ctx context.Context, v string) llm.Answer {
	sl, _ := plan.Order(plan.Inventory())
	var facts, tmpl strings.Builder
	var ids []string
	for _, x := range sl {
		fmt.Fprintf(&facts, "%s %s week %d traffic %d risk %s. ", x.ID, x.Endpoint, x.Week, x.Traffic, x.Risk)
		ids = append(ids, x.ID)
	}
	first, last := sl[0], sl[len(sl)-1]
	fmt.Fprintf(&tmpl, "Start with [%s] %s: busiest and no money risk, so it proves the router and the kill switch. ", first.ID, first.Endpoint)
	fmt.Fprintf(&tmpl, "Money writes come last: [%s] %s only after the reads ahead of it run clean in shadow. ", last.ID, last.Endpoint)
	tmpl.WriteString("Each slice ships behind a route flag that sends it back to legacy.")
	return s.ask(ctx, v, "plan", sysPlan, fmt.Sprintf("Facts: %s\nFirst slice: %s %s (risk %s). Last slice: %s %s (risk %s).\nWrite two sentences: why [%s] is the safest place to start, and why [%s] must wait for the others.", facts.String(), first.ID, first.Endpoint, first.Risk, last.ID, last.Endpoint, last.Risk, first.ID, last.ID), facts.String(), ids, []string{"[" + first.ID + "]", "[" + last.ID + "]"}, tmpl.String(), 100)
}

func (s *Server) samples(w http.ResponseWriter, r *http.Request) {
	write(w, 200, review.Samples())
}

type reviewReq struct {
	Code string `json:"code"`
}

func (s *Server) reviewAnswer(ctx context.Context, v, code string) (review.Result, llm.Answer, error) {
	res, err := review.Check(code)
	if err != nil {
		return res, llm.Answer{}, err
	}
	if len(res.Findings) == 0 {
		return res, llm.Answer{Text: "No money-path rule fired. A person still reads the diff and the test plan has to pass before merge.", Source: "code", Tier: "none", Label: "no model call needed"}, nil
	}
	var facts, tmpl strings.Builder
	var ids []string
	for _, f := range res.Findings {
		fmt.Fprintf(&facts, "%s line %d %s: %s. ", f.ID, f.Line, f.Title, f.Detail)
		fmt.Fprintf(&tmpl, "[%s] %s (line %d). ", f.ID, f.Title, f.Line)
		ids = append(ids, f.ID)
	}
	fmt.Fprintf(&facts, "Verdict %s: %s.", res.Verdict, res.Reason)
	fb := tmpl.String() + "Verdict: " + res.Verdict + ". " + res.Reason + "."
	sys := "You write a code review note on agent-written payment code. Reply in exactly two sentences. Put each finding id in square brackets such as [MP-1] and use the verdict word. Use only the facts given; never write a number that is not in the facts."
	a := s.ask(ctx, v, "rev:"+code, sys, fmt.Sprintf("Facts: %s\nWrite two sentences: name each finding id in square brackets, and say the verdict is %s because of the reason given.", facts.String(), res.Verdict), facts.String(), ids, append(bracket(ids), res.Verdict), fb, 100)
	return res, a, nil
}

func (s *Server) review(w http.ResponseWriter, r *http.Request) {
	var req reviewReq
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&req)
	res, note, err := s.reviewAnswer(r.Context(), visitor(r), req.Code)
	if err != nil {
		write(w, 400, map[string]string{"error": "that is not parseable Go: " + err.Error()})
		return
	}
	write(w, 200, map[string]any{"result": res, "note": note})
}

// Prewarm asks for the guided answers so the first visitor gets them from cache.
func (s *Server) Prewarm() {
	if s.llm == nil {
		return
	}
	ctx := context.Background()
	for attempt := 0; attempt < 6; attempt++ {
		done := s.planAnswer(ctx, "prewarm").Source != "template"
		for _, sm := range review.Samples() {
			_, a, _ := s.reviewAnswer(ctx, "prewarm", sm.Code)
			done = done && a.Source != "template"
		}
		if done {
			return
		}
		time.Sleep(30 * time.Second)
	}
}

func bracket(ids []string) []string {
	out := make([]string, len(ids))
	for i, id := range ids {
		out[i] = "[" + id + "]"
	}
	return out
}
