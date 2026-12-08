// Package server exposes the analysis, the model-written review, the approval gate and the evaluation over HTTP.
package server

import (
	"context"
	"encoding/json"
	"io/fs"
	"math"
	"net"
	"net/http"
	"strings"
	"sync"
	"time"

	"rolloutgate/internal/burn"
	"rolloutgate/internal/eval"
	"rolloutgate/internal/llm"
	"rolloutgate/internal/review"
	"rolloutgate/internal/sim"
)

const system = "You write short blameless incident reviews for an SRE team. Use only the facts given and no other numbers. " +
	"Cite a change as [E1] using the ids in the facts. Name no people. Three short sentences: what happened, the likely cause, what to do."

type Audit struct {
	At        string `json:"at"`
	Scenario  string `json:"scenario"`
	Action    string `json:"action"`
	Target    string `json:"target"`
	Simulated string `json:"simulated"`
}

type Server struct {
	mux     *http.ServeMux
	llm     *llm.Client
	specs   map[string]sim.Spec
	order   []string
	mu      sync.Mutex
	reviews map[string]llm.Answer
	audit   []Audit
	evalRep eval.Report
}

func New(gatewayURL string, static fs.FS) *Server {
	s := &Server{mux: http.NewServeMux(), llm: llm.New(gatewayURL), specs: map[string]sim.Spec{}, reviews: map[string]llm.Answer{}, evalRep: eval.Run()}
	for _, sp := range sim.Guided() {
		s.specs[sp.ID] = sp
		s.order = append(s.order, sp.ID)
	}
	s.mux.HandleFunc("/health", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, map[string]string{"status": "ok"}) })
	s.mux.HandleFunc("/api/scenarios", s.scenarios)
	s.mux.HandleFunc("/api/analysis/", s.analysis)
	s.mux.HandleFunc("/api/review/", s.review)
	s.mux.HandleFunc("/api/approve/", s.approve)
	s.mux.HandleFunc("/api/audit", func(w http.ResponseWriter, r *http.Request) { s.mu.Lock(); defer s.mu.Unlock(); writeJSON(w, s.audit) })
	s.mux.HandleFunc("/api/eval", func(w http.ResponseWriter, r *http.Request) { writeJSON(w, s.evalRep) })
	s.mux.Handle("/", http.FileServer(http.FS(static)))
	return s
}

func (s *Server) ServeHTTP(w http.ResponseWriter, r *http.Request) { s.mux.ServeHTTP(w, r) }

func writeJSON(w http.ResponseWriter, v any) {
	w.Header().Set("content-type", "application/json")
	_ = json.NewEncoder(w).Encode(v)
}

func (s *Server) scenarios(w http.ResponseWriter, r *http.Request) {
	type item struct{ ID, Title, Blurb string }
	var out []item
	for _, id := range s.order {
		sp := s.specs[id]
		out = append(out, item{sp.ID, sp.Title, sp.Blurb})
	}
	writeJSON(w, out)
}

func (s *Server) scenario(r *http.Request, prefix string) (*sim.Scenario, bool) {
	sp, ok := s.specs[strings.TrimPrefix(r.URL.Path, prefix)]
	if !ok {
		return nil, false
	}
	return sim.Build(sp), true
}

type chart struct {
	Recent    []float64      `json:"recentErrPct"`
	RecentCan []float64      `json:"recentCanaryErrPct,omitempty"`
	RecentBas []float64      `json:"recentBaselineErrPct,omitempty"`
	Hourly    []float64      `json:"hourlyErrPct"`
	EventMin  map[string]int `json:"eventRecentIndex"`
	EventHr   map[string]int `json:"eventHourIndex"`
}

func pct(t, e int) float64 {
	if t == 0 {
		return 0
	}
	return math.Round(float64(e)/float64(t)*10000) / 100
}

func buildChart(sc *sim.Scenario, evs []sim.Event) chart {
	const recent = 90
	c := chart{EventMin: map[string]int{}, EventHr: map[string]int{}}
	end := sim.Minutes - 1
	for m := end - recent + 1; m <= end; m++ {
		c.Recent = append(c.Recent, pct(sc.All.Total[m], sc.All.Err[m]))
		if sc.CanaryS != nil {
			c.RecentCan = append(c.RecentCan, pct(sc.CanaryS.Total[m], sc.CanaryS.Err[m]))
			c.RecentBas = append(c.RecentBas, pct(sc.BaselineS.Total[m], sc.BaselineS.Err[m]))
		}
	}
	for h := 0; h < sim.Minutes/60; h++ {
		var t, e int
		for m := h * 60; m < h*60+60; m++ {
			t += sc.All.Total[m]
			e += sc.All.Err[m]
		}
		c.Hourly = append(c.Hourly, pct(t, e))
	}
	for _, e := range evs {
		if i := e.Minute - (end - recent + 1); i >= 0 {
			c.EventMin[e.ID] = i
		}
		c.EventHr[e.ID] = e.Minute / 60
	}
	return c
}

func (s *Server) analysis(w http.ResponseWriter, r *http.Request) {
	sc, ok := s.scenario(r, "/api/analysis/")
	if !ok {
		http.NotFound(w, r)
		return
	}
	a := review.Analyze(sc)
	writeJSON(w, struct {
		review.Analysis
		Chart chart             `json:"chart"`
		Clock map[string]string `json:"eventClock"`
	}{a, buildChart(sc, sc.Events), clocks(sc.Events)})
}

func clocks(evs []sim.Event) map[string]string {
	m := map[string]string{}
	for _, e := range evs {
		m[e.ID] = sim.Clock(e.Minute)
	}
	return m
}

func visitor(r *http.Request) string {
	if f := r.Header.Get("x-forwarded-for"); f != "" {
		return strings.TrimSpace(strings.Split(f, ",")[0])
	}
	h, _, _ := net.SplitHostPort(r.RemoteAddr)
	return h
}

type reviewResp struct {
	llm.Answer
	FollowUps []review.FollowUp `json:"followUps"`
}

func (s *Server) doReview(ctx context.Context, sc *sim.Scenario, who string) llm.Answer {
	s.mu.Lock()
	if a, ok := s.reviews[sc.ID]; ok {
		s.mu.Unlock()
		return a
	}
	s.mu.Unlock()
	an := review.Analyze(sc)
	facts := review.Facts(an)
	ans := s.llm.Ask(ctx, system, "Facts:\n"+facts+"\nWrite the review.", facts, review.Template(an), who, 110)
	if ans.Source == "model" {
		s.mu.Lock()
		s.reviews[sc.ID] = ans
		s.mu.Unlock()
	}
	return ans
}

func (s *Server) review(w http.ResponseWriter, r *http.Request) {
	sc, ok := s.scenario(r, "/api/review/")
	if !ok {
		http.NotFound(w, r)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 110*time.Second)
	defer cancel()
	writeJSON(w, reviewResp{s.doReview(ctx, sc, visitor(r)), review.Analyze(sc).FollowUps})
}

// Prewarm fills the review cache for the guided scenarios so a visitor does not wait on the CPU model.
// A busy gateway is retried every minute, up to 20 rounds.
func (s *Server) Prewarm() {
	for round := 0; round < 20; round++ {
		left := 0
		for _, id := range s.order {
			ctx, cancel := context.WithTimeout(context.Background(), 100*time.Second)
			if a := s.doReview(ctx, sim.Build(s.specs[id]), "prewarm"); a.Source != "model" {
				left++
			}
			cancel()
		}
		if left == 0 {
			return
		}
		time.Sleep(time.Minute)
	}
}

// simulate extends the series with baseline-rate minutes and returns how long until no paging rule fires.
func simulate(sc *sim.Scenario) (int, float64) {
	base := sc.All.Ratio(1439, 1440)
	t := append([]int(nil), sc.All.Total...)
	e := append([]int(nil), sc.All.Err...)
	for i := 1; i <= 400; i++ {
		t = append(t, 800)
		e = append(e, int(800*base))
		if burn.Evaluate(burn.Series{Total: t, Err: e}, sc.SLO, len(t)-1).Severity != "page" {
			return i, math.Round(burn.Rate(base, sc.SLO)*100) / 100
		}
	}
	return -1, math.Round(burn.Rate(base, sc.SLO)*100) / 100
}

func (s *Server) approve(w http.ResponseWriter, r *http.Request) {
	sc, ok := s.scenario(r, "/api/approve/")
	if !ok || r.Method != http.MethodPost {
		http.NotFound(w, r)
		return
	}
	a := review.Analyze(sc)
	if a.Action.Kind == "none" {
		http.Error(w, `{"error":"nothing to approve: no page and no ticket"}`, http.StatusConflict)
		return
	}
	sim := "Ticket opened (simulated)."
	if a.Burn.Severity == "page" {
		mins, b := simulate(sc)
		sim = "Simulated: error ratio returns to baseline (burn " + strings.TrimRight(strings.TrimRight(jsonNum(b), "0"), ".") + "x); the paging rules stop firing about " + jsonNum(float64(mins)) + " minutes after the action."
	}
	au := Audit{At: time.Now().UTC().Format(time.RFC3339), Scenario: sc.ID, Action: a.Action.Kind, Target: a.Action.Target, Simulated: sim}
	s.mu.Lock()
	s.audit = append(s.audit, au)
	s.mu.Unlock()
	writeJSON(w, au)
}

func jsonNum(f float64) string { b, _ := json.Marshal(f); return string(b) }
