package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

// The page's default service.
var api = Inputs{RPS: 400, Target: 10, PodRPS: 80, MaxPods: 30, PodCPU: 1, MaxNodes: 6, NodeCPU: 8,
	ConnsPerPod: 20, MaxConns: 400, QueriesPerReq: 3, QueryMs: 1, DBCPUs: 8, JobsPerReq: 0.2, Workers: 30, JobsPerWorkerS: 15}

func TestConnectionsBreakFirstByHand(t *testing.T) {
	// 385 usable connections / 20 per pod = 19 pods; 19 pods * 56 rps = 1064 rps = 2.66x.
	p := Analyze(api)[0]
	if p.ID != "conns" || p.BreaksX != 2.66 || !p.Over {
		t.Fatalf("got %s at %gx over=%v", p.ID, p.BreaksX, p.Over)
	}
}

func TestPlanReachesTarget(t *testing.T) {
	steps, after := Plan(api)
	if len(steps) == 0 || steps[0].Part != "conns" {
		t.Fatalf("steps %+v", steps)
	}
	for _, p := range Analyze(after) {
		if p.Over {
			t.Fatalf("%s still breaks at %gx after %d steps", p.ID, p.BreaksX, len(steps))
		}
	}
}

func TestPlanReachesTargetAtTheExtreme(t *testing.T) {
	in := api
	in.Target = 100
	_, after := Plan(in)
	for _, p := range Analyze(after) {
		if p.Over {
			t.Fatalf("%s still breaks at %gx", p.ID, p.BreaksX)
		}
	}
}

func TestWrongInputNamesTheField(t *testing.T) {
	h := newHandler()
	for body, want := range map[string]string{`{"rps":0}`: `"field":"rps"`, `{"rps":"x"}`: `"field":"body"`} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest("POST", "/api/analyze", strings.NewReader(body)))
		if w.Code != http.StatusBadRequest || !strings.Contains(w.Body.String(), want) {
			t.Fatalf("%s: %d %s", body, w.Code, w.Body)
		}
	}
}
