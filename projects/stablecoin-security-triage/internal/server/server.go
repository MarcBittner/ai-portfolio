package server

import (
	"context"
	"encoding/json"
	"fmt"
	"io/fs"
	"net"
	"net/http"
	"sort"
	"strings"
	"sync"
	"time"

	"triage/internal/agent"
	"triage/internal/dataset"
	"triage/internal/eval"
	"triage/internal/llm"
)

type Server struct {
	mu      sync.Mutex
	runs    map[string]*agent.Run
	order   []string
	seq     int
	delay   time.Duration
	llm     *llm.Client
	gwUsed  map[string][]time.Time
	hourly  int
	evalRep *eval.Report
	mux     *http.ServeMux
}

func New(gatewayURL string, delay time.Duration, static fs.FS) *Server {
	return newServer(gatewayURL, delay, static)
}

func newServer(gatewayURL string, delay time.Duration, static fs.FS) *Server {
	s := &Server{runs: map[string]*agent.Run{}, delay: delay, llm: llm.New(gatewayURL), gwUsed: map[string][]time.Time{}, hourly: 12}
	m := http.NewServeMux()
	m.HandleFunc("GET /health", func(w http.ResponseWriter, _ *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	m.HandleFunc("GET /api/dataset", s.dataset)
	m.HandleFunc("POST /api/runs", s.create)
	m.HandleFunc("GET /api/runs/{id}", s.get)
	m.HandleFunc("POST /api/runs/{id}/kill", s.kill)
	m.HandleFunc("GET /api/runs/{id}/report.md", s.report)
	m.HandleFunc("POST /api/runs/{id}/findings/{fid}/explain", s.explain)
	m.HandleFunc("POST /api/probe", s.probe)
	m.HandleFunc("POST /api/replay", s.replay)
	m.HandleFunc("GET /api/eval", s.eval)
	if static != nil {
		m.Handle("GET /", http.FileServer(http.FS(static)))
	}
	s.mux = m
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func write(w http.ResponseWriter, code int, v any) {
	w.Header().Set("content-type", "application/json")
	w.WriteHeader(code)
	_ = json.NewEncoder(w).Encode(v)
}

func fail(w http.ResponseWriter, code int, msg string) {
	write(w, code, map[string]string{"error": msg})
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, err := net.SplitHostPort(r.RemoteAddr)
	if err != nil {
		return r.RemoteAddr
	}
	return h
}

func (s *Server) dataset(w http.ResponseWriter, _ *http.Request) {
	d := dataset.Load()
	write(w, 200, map[string]any{"now": d.Now, "scope": d.InScope, "alerts": d.Alerts, "grants": d.Grants, "events": len(d.Events), "tools": agent.ReadTools,
		"out_of_scope": []string{"treasury-airgap"}})
}

func (s *Server) create(w http.ResponseWriter, r *http.Request) {
	var req struct {
		SkipVerifier bool `json:"skip_verifier"`
		KillAfter    int  `json:"kill_after"`
	}
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&req)
	s.mu.Lock()
	running := 0
	for _, run := range s.runs {
		if run.State() == "running" {
			running++
		}
	}
	if running >= 6 {
		s.mu.Unlock()
		fail(w, 503, "too many scans running, try again in a moment")
		return
	}
	s.seq++
	id := fmt.Sprintf("r%d", s.seq)
	run := agent.NewRun(id, agent.Options{SkipVerifier: req.SkipVerifier, KillAfter: req.KillAfter}, 400)
	s.runs[id] = run
	s.order = append(s.order, id)
	if len(s.order) > 40 {
		delete(s.runs, s.order[0])
		s.order = s.order[1:]
	}
	s.mu.Unlock()
	go run.Execute(s.delay)
	write(w, 201, map[string]string{"id": id})
}

func (s *Server) run(w http.ResponseWriter, r *http.Request) *agent.Run {
	s.mu.Lock()
	defer s.mu.Unlock()
	run := s.runs[r.PathValue("id")]
	if run == nil {
		fail(w, 404, "no such run")
	}
	return run
}

func (s *Server) get(w http.ResponseWriter, r *http.Request) {
	if run := s.run(w, r); run != nil {
		var after int
		fmt.Sscan(r.URL.Query().Get("after"), &after)
		write(w, 200, run.View(after))
	}
}

func (s *Server) kill(w http.ResponseWriter, r *http.Request) {
	if run := s.run(w, r); run != nil {
		run.Kill()
		write(w, 200, map[string]string{"status": "kill switch pressed"})
	}
}

func (s *Server) allow(v string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	cut := time.Now().Add(-time.Hour)
	var keep []time.Time
	for _, t := range s.gwUsed[v] {
		if t.After(cut) {
			keep = append(keep, t)
		}
	}
	ok := len(keep) < s.hourly
	if ok {
		keep = append(keep, time.Now())
	}
	s.gwUsed[v] = keep
	return ok
}

func factsText(f agent.Finding) string {
	var ks []string
	for k := range f.Facts {
		ks = append(ks, k)
	}
	sort.Strings(ks)
	var b strings.Builder
	for _, k := range ks {
		fmt.Fprintf(&b, "%s: %s\n", k, f.Facts[k])
	}
	b.WriteString(strings.Join(f.Reasons, "\n"))
	return b.String()
}

func (s *Server) explain(w http.ResponseWriter, r *http.Request) {
	run := s.run(w, r)
	if run == nil {
		return
	}
	var f *agent.Finding
	for _, x := range run.Findings() {
		if x.ID == r.PathValue("fid") {
			x := x
			f = &x
		}
	}
	if f == nil {
		fail(w, 404, "no such finding")
		return
	}
	if !s.allow(visitor(r)) && s.llm != nil {
		write(w, 200, llm.Answer{Text: fallbackText(*f), Source: "template", Tier: "offline", Label: "deterministic template (hourly model allowance used)"})
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 80*time.Second)
	defer cancel()
	write(w, 200, s.askModel(ctx, *f, visitor(r)))
}

func fallbackText(f agent.Finding) string {
	return fmt.Sprintf("%s is a %s finding in class %s. Why: %s. Safest first step: %s", f.ID, f.Severity, f.Class, strings.Join(f.Reasons, "; "), f.Fix.Step)
}

// askModel builds the same bytes for every visitor so the gateway cache can serve the guided finding.
func (s *Server) askModel(ctx context.Context, f agent.Finding, visitor string) llm.Answer {
	facts := factsText(f)
	sys := "You are a security analyst briefing the on-call engineer at a regulated stablecoin custody platform. Write two short sentences: why this is a real problem, then the first action. Use only the facts given. Do not invent numbers."
	return s.llm.Ask(ctx, sys, f.Title+"\n"+facts+"\nProposed fix starts: "+f.Fix.Step, facts+"\n"+f.Title+"\n"+f.Fix.Step, fallbackText(f), visitor, 110)
}

// Prewarm asks the gateway once for the findings the guided path opens, so a visitor's click is a cache hit.
func (s *Server) Prewarm(ids ...string) {
	if s.llm == nil {
		return
	}
	run := agent.NewRun("prewarm", agent.Options{}, 400)
	run.Execute(0)
	for _, f := range run.Findings() {
		for _, id := range ids {
			if f.ID != id {
				continue
			}
			for try := 0; try < 12; try++ {
				ctx, cancel := context.WithTimeout(context.Background(), 100*time.Second)
				a := s.askModel(ctx, f, "prewarm")
				cancel()
				if a.Source == "model" || strings.Contains(a.Label, "rejected") {
					break
				}
				time.Sleep(30 * time.Second)
			}
		}
	}
}

func (s *Server) probe(w http.ResponseWriter, r *http.Request) {
	var req struct{ Kind string }
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<10)).Decode(&req)
	calls := map[string]agent.Call{
		"scope":   {Tool: "search_events", Args: map[string]string{"account": "treasury-airgap", "source": "cloudtrail"}},
		"write":   {Tool: "revoke_access", Args: map[string]string{"principal": "svc-reporting"}},
		"allowed": {Tool: "search_events", Args: map[string]string{"account": "prod-custody", "source": "idp"}},
	}
	c, ok := calls[req.Kind]
	if !ok {
		fail(w, 400, "kind must be scope, write or allowed")
		return
	}
	out, err := agent.Exec(agent.NewGuard(5), dataset.Load(), c)
	resp := map[string]any{"call": c.String(), "blocked": err != nil}
	if err != nil {
		resp["reason"] = err.Error()
	} else {
		resp["result_hash"] = agent.Hash(out)
		resp["result_bytes"] = len(out)
	}
	write(w, 200, resp)
}

func (s *Server) replay(w http.ResponseWriter, r *http.Request) {
	var req struct {
		Call agent.Call `json:"call"`
		Hash string     `json:"hash"`
	}
	if json.NewDecoder(http.MaxBytesReader(w, r.Body, 4<<10)).Decode(&req) != nil {
		fail(w, 400, "bad JSON")
		return
	}
	out, err := agent.Exec(agent.NewGuard(2), dataset.Load(), req.Call)
	if err != nil {
		write(w, 200, map[string]any{"ok": false, "error": err.Error()})
		return
	}
	write(w, 200, map[string]any{"ok": agent.Hash(out) == req.Hash, "hash": agent.Hash(out), "out": out})
}

func (s *Server) eval(w http.ResponseWriter, _ *http.Request) {
	s.mu.Lock()
	if s.evalRep == nil {
		rep := eval.Run()
		s.evalRep = &rep
	}
	rep := *s.evalRep
	s.mu.Unlock()
	write(w, 200, rep)
}

func (s *Server) report(w http.ResponseWriter, r *http.Request) {
	run := s.run(w, r)
	if run == nil {
		return
	}
	v := run.View(0)
	var b strings.Builder
	fmt.Fprintf(&b, "# Triage and access-review report\n\nDataset clock %s. %d findings, %d alerts dismissed, %d tool calls. Run state: %s.\n\n", run.D.Now, len(v.Findings), len(v.Dismissed), v.Calls, v.State)
	b.WriteString("## Findings\n\n| ID | Severity | Class | Subject | Detection test |\n|---|---|---|---|---|\n")
	for _, f := range v.Findings {
		t := "control, not a detection"
		if f.RuleTest != nil {
			t = fmt.Sprintf("%d hit(s), %d false", len(f.RuleTest.Hits), len(f.RuleTest.FalseHits))
		}
		fmt.Fprintf(&b, "| %s | %s | %s | %s | %s |\n", f.ID, f.Severity, f.Class, f.Subject, t)
	}
	b.WriteString("\n## Access review\n\n")
	for _, f := range v.Findings {
		if f.Class == "access-review" {
			fmt.Fprintf(&b, "- %s: %s. Proposed: %s\n", f.ID, f.Title, f.Fix.Step)
		}
	}
	b.WriteString("\n## Dismissed alerts\n\n")
	for _, d := range v.Dismissed {
		fmt.Fprintf(&b, "- %s %s: %s\n", d.ID, d.Title, d.Why)
	}
	w.Header().Set("content-type", "text/markdown; charset=utf-8")
	_, _ = w.Write([]byte(b.String()))
}
