package server

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func newTS(t *testing.T, gw string) *httptest.Server {
	ts := httptest.NewServer(New(gw, fstest.MapFS{"index.html": {Data: []byte("ok")}}))
	t.Cleanup(ts.Close)
	return ts
}

func get(t *testing.T, ts *httptest.Server, p string, v any) int {
	resp, err := http.Get(ts.URL + p)
	if err != nil {
		t.Fatal(err)
	}
	defer resp.Body.Close()
	if v != nil {
		_ = json.NewDecoder(resp.Body).Decode(v)
	}
	return resp.StatusCode
}

func TestHealthAndScenarios(t *testing.T) {
	ts := newTS(t, "")
	if get(t, ts, "/health", nil) != 200 {
		t.Fatal("health")
	}
	var l []map[string]string
	get(t, ts, "/api/scenarios", &l)
	if len(l) != 4 {
		t.Fatalf("%v", l)
	}
	if get(t, ts, "/api/analysis/nope", nil) != 404 {
		t.Fatal("unknown scenario must 404")
	}
}

func TestCanaryAnalysisAndApproval(t *testing.T) {
	ts := newTS(t, "")
	var a struct {
		Culprit string
		Burn    struct{ Severity string }
		Gate    struct{ Action string }
	}
	get(t, ts, "/api/analysis/canary-bad-image", &a)
	if a.Culprit != "E1" || a.Burn.Severity != "page" || a.Gate.Action != "rollback" {
		t.Fatalf("%+v", a)
	}
	resp, _ := http.Post(ts.URL+"/api/approve/canary-bad-image", "application/json", nil)
	if resp.StatusCode != 200 {
		t.Fatalf("approve %d", resp.StatusCode)
	}
	var au []Audit
	get(t, ts, "/api/audit", &au)
	if len(au) != 1 || !strings.Contains(au[0].Simulated, "Simulated") {
		t.Fatalf("%+v", au)
	}
	resp, _ = http.Post(ts.URL+"/api/approve/node-drain-blip", "application/json", nil)
	if resp.StatusCode != http.StatusConflict {
		t.Fatalf("blip has nothing to approve, got %d", resp.StatusCode)
	}
}

func TestReviewFallsBackToLabelledTemplate(t *testing.T) {
	ts := newTS(t, "")
	resp, _ := http.Post(ts.URL+"/api/review/slow-config-leak", "application/json", nil)
	var r struct{ Source, Label, Text string }
	_ = json.NewDecoder(resp.Body).Decode(&r)
	if r.Source != "template" || r.Label == "" || !strings.Contains(r.Text, "[E1]") {
		t.Fatalf("%+v", r)
	}
}
