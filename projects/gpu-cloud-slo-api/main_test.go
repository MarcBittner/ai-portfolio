package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func recommendedDefinition(f Fleet) Definition {
	d := DefaultDefinition()
	d.Signals = map[string]bool{}
	for _, id := range Recommended(f) {
		d.Signals[id] = true
	}
	return d
}

func TestRecommendedKeepsPredictiveSignalsOnly(t *testing.T) {
	got := strings.Join(Recommended(Simulate(seed)), ",")
	want := "k8s_node_not_ready,bmc_gpu_temp_critical,dcgm_xid,nvlink_crc,ib_link_downed,ufm_link_flap"
	if got != want {
		t.Fatalf("got %s", got)
	}
}

func TestChoosingPredictiveSignalsFixesBudgetAndNoise(t *testing.T) {
	f := Simulate(seed)
	all, good := Evaluate(f, DefaultDefinition()), Evaluate(f, recommendedDefinition(f))
	for i := range all.SLOs {
		if all.SLOs[i].State != "budget spent" {
			t.Errorf("%s with every signal: %+v", all.SLOs[i].ID, all.SLOs[i])
		}
		if good.SLOs[i].State == "budget spent" || good.SLOs[i].BadFeltPct <= all.SLOs[i].BadFeltPct {
			t.Errorf("%s with chosen signals: %+v", good.SLOs[i].ID, good.SLOs[i])
		}
	}
	if good.BurnRate.NoisePages >= all.BurnRate.NoisePages || good.BurnRate.Pages >= good.Threshold.Pages {
		t.Errorf("paging: all %+v chosen %+v threshold %+v", all.BurnRate, good.BurnRate, good.Threshold)
	}
}

func TestBurnRateNeedsBothWindows(t *testing.T) {
	bad := make([]bool, buckets*nodes)
	mark := func(from, to int) {
		for b := from; b < to; b++ {
			bad[b*nodes] = true
		}
	}
	d := DefaultDefinition()
	d.SlowBurn = 1000
	mark(100, 104)
	if p := burnPages(bad, 0, 0.005, d, "node"); len(p) != 0 {
		t.Fatalf("20 minutes on one node paged: %+v", p)
	}
	mark(500, 512)
	p := burnPages(bad, 0, 0.005, d, "node")
	if len(p) != 1 || p[0].Start != 506 || p[0].End != 512 {
		t.Fatalf("an hour on one node: %+v", p)
	}
}

func TestAPI(t *testing.T) {
	h := Handler(Simulate(seed))
	get := func(path string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(http.MethodGet, path, nil))
		return w
	}
	for _, path := range []string{"/", "/health", "/openapi.json", "/api/v1/reliability", "/api/v1/slos", "/api/v1/signals",
		"/api/v1/alerts", "/api/v1/incidents", "/api/v1/incidents/1", "/metrics", "/api/v1/rules"} {
		if w := get(path); w.Code != 200 {
			t.Errorf("%s = %d", path, w.Code)
		}
	}
	for path, code := range map[string]int{
		"/api/v1/slos?signals=nope": 400, "/api/v1/slos?target_gpu=100": 400, "/api/v1/slos?fast_burn=NaN": 400,
		"/api/v1/incidents/999": 404,
	} {
		if w := get(path); w.Code != code {
			t.Errorf("%s = %d, want %d", path, w.Code, code)
		}
	}
	var state struct {
		In []string `json:"signals_in_sli"`
	}
	if err := json.Unmarshal(get("/api/v1/reliability?signals=dcgm_xid").Body.Bytes(), &state); err != nil || len(state.In) != 1 {
		t.Fatal(err, state)
	}
	rules := get("/api/v1/rules?signals=dcgm_xid&target_gpu=99").Body.String()
	for _, want := range []string{`signal=~"dcgm_xid"`, ">= 14.4 * 0.01 and", "ErrorBudgetBurn_gpu_6h"} {
		if !strings.Contains(rules, want) {
			t.Errorf("rules missing %q:\n%s", want, rules)
		}
	}
	if strings.Contains(rules, "slo-fabric") {
		t.Error("an SLI with no signals produced rules")
	}
}
