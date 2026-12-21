package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"crosschainrelay/relay"
)

func TestHealth(t *testing.T) {
	rec := httptest.NewRecorder()
	handler().ServeHTTP(rec, httptest.NewRequest("GET", "/health", nil))
	if rec.Code != 200 {
		t.Fatal(rec.Code)
	}
}

func TestRunEndpointMatchesLibrary(t *testing.T) {
	s, _ := relay.ScenarioByID("reorg-weak-finality")
	body, _ := json.Marshal(s.Params)
	rec := httptest.NewRecorder()
	handler().ServeHTTP(rec, httptest.NewRequest("POST", "/api/run", strings.NewReader(string(body))))
	var res relay.Result
	if err := json.Unmarshal(rec.Body.Bytes(), &res); err != nil {
		t.Fatal(err)
	}
	if rec.Code != 200 || res.AllPass {
		t.Fatalf("code %d allPass %v", rec.Code, res.AllPass)
	}
}

func TestRunEndpointRejectsBadInput(t *testing.T) {
	for _, body := range []string{`{"messages":99}`, `{"nope":1}`, `not json`} {
		rec := httptest.NewRecorder()
		handler().ServeHTTP(rec, httptest.NewRequest("POST", "/api/run", strings.NewReader(body)))
		if rec.Code < 400 || rec.Code >= 500 {
			t.Errorf("%q -> %d", body, rec.Code)
		}
	}
}

func TestIndexServed(t *testing.T) {
	rec := httptest.NewRecorder()
	handler().ServeHTTP(rec, httptest.NewRequest(http.MethodGet, "/", nil))
	if rec.Code != 200 || !strings.Contains(rec.Body.String(), "exactly once") {
		t.Fatal(rec.Code)
	}
}

func TestEvalPasses(t *testing.T) {
	if eval() != 0 {
		t.Fatal("eval failed")
	}
}
