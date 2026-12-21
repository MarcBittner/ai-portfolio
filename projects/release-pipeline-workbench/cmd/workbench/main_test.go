package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func call(t *testing.T, h http.Handler, method, path, body string) (int, map[string]any) {
	t.Helper()
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	var out map[string]any
	json.Unmarshal(rec.Body.Bytes(), &out)
	return rec.Code, out
}

func TestReleaseOverHTTPSurvivesAWorkerRestartAndRefusesChangedCode(t *testing.T) {
	h := newServer()
	code, run := call(t, h, "POST", "/api/runs", `{"service":"checkout-api","scenario":"worker-crash"}`)
	if code != 201 || run["status"] != "worker-down" {
		t.Fatalf("%d %v", code, run["status"])
	}
	id := run["id"].(string)
	_, run = call(t, h, "POST", "/api/runs/"+id+"/worker", `{"version":"v1"}`)
	if run["status"] != "waiting" {
		t.Fatalf("status %v", run["status"])
	}
	_, run = call(t, h, "POST", "/api/runs/"+id+"/worker", `{"version":"v2"}`)
	if run["status"] != "failed" || !strings.Contains(run["error"].(string), "history has") {
		t.Fatalf("status %v error %v", run["status"], run["error"])
	}
	code, _ = call(t, h, "POST", "/api/runs/"+id+"/worker", `{"version":"v1"}`)
	if code != 409 {
		t.Fatalf("a failed workflow must not restart, got %d", code)
	}
}

func TestSignalIsValidated(t *testing.T) {
	h := newServer()
	_, run := call(t, h, "POST", "/api/runs", `{"service":"checkout-api","scenario":"clean"}`)
	id := run["id"].(string)
	if code, _ := call(t, h, "POST", "/api/runs/"+id+"/signal", `{"name":"approve-promotion","payload":"maybe"}`); code != 400 {
		t.Fatalf("got %d", code)
	}
	call(t, h, "POST", "/api/runs/"+id+"/signal", `{"name":"approve-promotion","payload":"approve"}`)
	_, run = call(t, h, "POST", "/api/runs/"+id+"/worker", `{"version":"v1"}`)
	if run["status"] != "completed" {
		t.Fatalf("status %v", run["status"])
	}
}

func TestUnknownInputsAre4xx(t *testing.T) {
	h := newServer()
	for _, c := range []struct{ m, p, b string }{
		{"POST", "/api/runs", `{"service":"nope","scenario":"clean"}`},
		{"POST", "/api/runs", `{"service":"checkout-api","scenario":"nope"}`},
		{"GET", "/api/runs/rel-9999", ""},
		{"POST", "/api/plan", `{"name":"checkout-api","options":["free-lunch"]}`},
		{"POST", "/api/plan", `{"name":"ledger-worker","options":[]}`},
	} {
		if code, _ := call(t, h, c.m, c.p, c.b); code < 400 || code >= 500 {
			t.Errorf("%s %s %s -> %d", c.m, c.p, c.b, code)
		}
	}
}

func TestPlanReportsSavings(t *testing.T) {
	h := newServer()
	_, out := call(t, h, "POST", "/api/plan", `{"name":"checkout-api","options":["cache","scan-early"]}`)
	b := out["before"].(map[string]any)["wall"].(float64)
	a := out["after"].(map[string]any)["wall"].(float64)
	if b-a != 294+180 {
		t.Fatalf("before %v after %v", b, a)
	}
}

func TestHealthAndIndex(t *testing.T) {
	h := newServer()
	if code, _ := call(t, h, "GET", "/health", ""); code != 200 {
		t.Fatal(code)
	}
	req := httptest.NewRequest("GET", "/", nil)
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, req)
	if rec.Code != 200 || !strings.Contains(rec.Body.String(), "Release pipeline workbench") {
		t.Fatalf("index %d", rec.Code)
	}
}
