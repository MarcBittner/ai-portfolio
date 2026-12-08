package server

import (
	"context"
	"encoding/json"
	"fmt"
	"io/fs"
	"net/http"
	"strconv"
	"strings"
	"sync"
	"time"

	"ssailab/internal/eval"
	"ssailab/internal/hls"
	"ssailab/internal/ladder"
	"ssailab/internal/llm"
	"ssailab/internal/load"
	"ssailab/internal/triage"
)

const sampleAt = 3606

type Server struct {
	mux     *http.ServeMux
	llm     *llm.Client
	cache   *hls.Cache
	loadMu  sync.Mutex
	mu      sync.Mutex
	used    map[string][]time.Time
	answers map[string]llm.Answer
	hourly  int
}

func New(gatewayURL string, static fs.FS) *Server {
	s := &Server{mux: http.NewServeMux(), llm: llm.New(gatewayURL), cache: hls.NewCache(), used: map[string][]time.Time{}, answers: map[string]llm.Answer{}, hourly: 12}
	s.mux.HandleFunc("GET /health", func(w http.ResponseWriter, r *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	s.mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) { write(w, 200, map[string]string{"status": "ok"}) })
	s.mux.HandleFunc("GET /api/meta", s.meta)
	s.mux.HandleFunc("GET /api/session/{id}/{file}", s.playlist)
	s.mux.HandleFunc("POST /api/build", s.build)
	s.mux.HandleFunc("POST /api/explain", s.explain)
	s.mux.HandleFunc("POST /api/load", s.load)
	s.mux.HandleFunc("GET /api/ladder", s.ladder)
	s.mux.HandleFunc("GET /api/incidents", s.incidents)
	s.mux.HandleFunc("POST /api/triage", s.triage)
	s.mux.HandleFunc("GET /api/eval", s.eval)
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

func (s *Server) meta(w http.ResponseWriter, r *http.Request) {
	type dd struct{ Kind, Rule, Title string }
	var defects []dd
	for _, d := range hls.Defects {
		defects = append(defects, dd{d.Kind, d.Rule, d.Title})
	}
	var devs []string
	for _, k := range []string{"tv", "roku", "mobile"} {
		devs = append(devs, k)
	}
	var rungs []string
	for _, c := range hls.Content {
		rungs = append(rungs, c.Name)
	}
	var pods []string
	for _, p := range hls.Pods {
		pods = append(pods, p.ID)
	}
	write(w, 200, map[string]any{"defects": defects, "devices": devs, "rungs": rungs, "pods": pods, "sampleAt": sampleAt, "rules": hls.Rules})
}

func opts(session, device, rung, pod string, at float64) hls.Options {
	if session == "" {
		session = "viewer-1"
	}
	if at <= 0 || at > 86400 {
		at = sampleAt
	}
	return hls.Options{Session: session, Device: device, At: at, Rung: rung, Pod: pod}
}

func (s *Server) playlist(w http.ResponseWriter, r *http.Request) {
	q := r.URL.Query()
	at, _ := strconv.ParseFloat(q.Get("at"), 64)
	file := strings.TrimSuffix(r.PathValue("file"), ".m3u8")
	o := opts(r.PathValue("id"), q.Get("device"), file, q.Get("pod"), at)
	set := hls.Build(o, s.cache)
	w.Header().Set("content-type", "application/vnd.apple.mpegurl")
	if file == "master" {
		_, _ = w.Write([]byte(set.Master))
		return
	}
	_, _ = w.Write([]byte(hls.Render(set.Media)))
}

type buildReq struct {
	Session string  `json:"session"`
	Device  string  `json:"device"`
	Rung    string  `json:"rung"`
	Pod     string  `json:"pod"`
	At      float64 `json:"at"`
	Inject  string  `json:"inject"`
}

type buildResp struct {
	Master   string        `json:"master"`
	Media    string        `json:"media"`
	Prev     string        `json:"prev,omitempty"`
	Rung     string        `json:"rung"`
	Pod      string        `json:"pod"`
	Creative []string      `json:"creatives"`
	Findings []hls.Finding `json:"findings"`
	Injected string        `json:"injected,omitempty"`
}

func (s *Server) doBuild(req buildReq) buildResp {
	set := hls.Build(opts(req.Session, req.Device, req.Rung, req.Pod, req.At), s.cache)
	var prev *hls.Playlist
	for _, d := range hls.Defects {
		if d.Kind == req.Inject {
			set, prev = hls.Inject(req.Inject, set)
		}
	}
	resp := buildResp{Master: set.Master, Media: hls.Render(set.Media), Rung: set.Rung.Name, Pod: set.Pod.ID, Injected: req.Inject}
	for _, a := range set.Pod.Ads {
		resp.Creative = append(resp.Creative, a.ID)
	}
	if prev != nil {
		resp.Prev = hls.Render(*prev)
	}
	resp.Findings = hls.Lint(hls.Input{Variants: set.Variants, Ads: set.Ads, Rung: set.Rung.Name, Cur: set.Media, Prev: prev})
	if resp.Findings == nil {
		resp.Findings = []hls.Finding{}
	}
	return resp
}

func (s *Server) build(w http.ResponseWriter, r *http.Request) {
	var req buildReq
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&req)
	write(w, 200, s.doBuild(req))
}

const sysExplain = "You write a short note for an ad-operations engineer about video playlist lint findings. Use only the facts given. Cite each finding id in square brackets, like [SSAI-04]. Two sentences. Do not use any numbers that are not in the facts."

func (s *Server) explain(w http.ResponseWriter, r *http.Request) {
	var req buildReq
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<14)).Decode(&req)
	b, note := s.explainNote(r.Context(), visitor(r), req)
	write(w, 200, map[string]any{"build": b, "note": note})
}

func (s *Server) explainNote(ctx context.Context, v string, req buildReq) (buildResp, llm.Answer) {
	b := s.doBuild(req)
	if len(b.Findings) == 0 {
		return b, llm.Answer{Text: "The playlist is clean: no finding to explain.", Source: "code", Tier: "none", Label: "no model call needed"}
	}
	var facts, tmpl strings.Builder
	var ids []string
	for _, f := range b.Findings {
		fmt.Fprintf(&facts, "%s (%s): %s. ", f.ID, f.Title, f.Detail)
		fmt.Fprintf(&tmpl, "[%s] %s: %s. ", f.ID, f.Title, f.Detail)
		ids = append(ids, f.ID)
	}
	fb := tmpl.String() + "Fix the ad insertion step and rebuild before this playlist reaches players."
	key := "x:" + req.Inject + ":" + b.Rung + ":" + b.Pod
	return b, s.ask(ctx, v, key, sysExplain, "Findings: "+facts.String(), facts.String(), ids, fb, 110)
}

func (s *Server) ask(ctx context.Context, v, key, system, prompt, facts string, ids []string, fallback string, max int) llm.Answer {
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
		s.mu.Lock()
		s.answers[key] = a
		s.mu.Unlock()
	}
	return a
}

type loadReq struct {
	Sessions  int `json:"sessions"`
	Refreshes int `json:"refreshes"`
	Workers   int `json:"workers"`
}

func (s *Server) load(w http.ResponseWriter, r *http.Request) {
	var req loadReq
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<12)).Decode(&req)
	if req.Sessions == 0 {
		req = loadReq{2000, 5, 16}
	}
	if !s.loadMu.TryLock() {
		write(w, 429, map[string]string{"error": "another load run is in progress, try again in a few seconds"})
		return
	}
	defer s.loadMu.Unlock()
	a := load.Run("no shared cache", nil, req.Sessions, req.Refreshes, req.Workers)
	b := load.Run("sharded cycle cache", hls.NewCache(), req.Sessions, req.Refreshes, req.Workers)
	write(w, 200, []load.Result{a, b})
}

func (s *Server) ladder(w http.ResponseWriter, r *http.Request) {
	g, err := strconv.ParseFloat(r.URL.Query().Get("minGain"), 64)
	if err != nil || g < 0 || g > 20 {
		g = 2
	}
	p, err := strconv.ParseFloat(r.URL.Query().Get("price"), 64)
	if err != nil || p <= 0 || p > 1 {
		p = 0.02
	}
	write(w, 200, ladder.Analyze(hls.Content, g, p))
}

func (s *Server) incidents(w http.ResponseWriter, r *http.Request) {
	sm := triage.Samples()
	for i := range sm {
		sm[i].Truth, sm[i].Decoy = "", ""
	}
	write(w, 200, sm)
}

const sysTriage = "You write a short note for an on-call video engineer. Use only the facts given. Cite evidence ids in square brackets, like [E1]. Two sentences: the likely cause, then the next step. Do not use any numbers that are not in the facts."

func (s *Server) triage(w http.ResponseWriter, r *http.Request) {
	var req struct{ ID string }
	_ = json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<12)).Decode(&req)
	d, note, ok := s.diagnose(r.Context(), visitor(r), req.ID)
	if !ok {
		write(w, 404, map[string]string{"error": "unknown incident"})
		return
	}
	write(w, 200, map[string]any{"diagnosis": d, "note": note})
}

func (s *Server) diagnose(ctx context.Context, v, id string) (triage.Diagnosis, llm.Answer, bool) {
	in, ok := triage.ByID(id)
	if !ok {
		return triage.Diagnosis{}, llm.Answer{}, false
	}
	d := triage.Diagnose(in)
	var facts, tmpl strings.Builder
	var ids []string
	fmt.Fprintf(&facts, "Cause chosen by code: %s. ", d.Label)
	for _, e := range d.Evidence {
		fmt.Fprintf(&facts, "%s: %s. ", e.ID, e.Text)
		fmt.Fprintf(&tmpl, "[%s] %s. ", e.ID, e.Text)
		ids = append(ids, e.ID)
	}
	fb := fmt.Sprintf("Likely cause: %s. %sNext: %s", d.Label, tmpl.String(), d.Next)
	return d, s.ask(ctx, v, "t:"+in.ID, sysTriage, facts.String()+"Next step by code: "+d.Next, facts.String()+d.Next, ids, fb, 90), true
}

// Prewarm asks for the guided answers so the first visitor gets them from cache; a busy model is retried a few times.
func (s *Server) Prewarm() {
	if s.llm == nil {
		return
	}
	ctx := context.Background()
	for attempt := 0; attempt < 6; attempt++ {
		done := true
		_, a := s.explainNote(ctx, "prewarm", buildReq{Inject: "codec-mismatch"})
		done = done && a.Source != "template"
		for _, in := range triage.Samples() {
			_, a, _ := s.diagnose(ctx, "prewarm", in.ID)
			done = done && a.Source != "template"
		}
		if done {
			return
		}
		time.Sleep(30 * time.Second)
	}
}

func (s *Server) eval(w http.ResponseWriter, r *http.Request) {
	dis := r.URL.Query().Get("disable")
	known := dis == ""
	for _, ru := range hls.Rules {
		if ru.ID == dis {
			known = true
		}
	}
	if !known {
		write(w, 400, map[string]string{"error": "unknown rule"})
		return
	}
	write(w, 200, eval.RunWith(dis))
}
