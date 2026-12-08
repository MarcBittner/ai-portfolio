package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func get(t *testing.T, h http.Handler, path string) (int, map[string]any) {
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest("GET", path, nil))
	var m map[string]any
	_ = json.Unmarshal(rec.Body.Bytes(), &m)
	return rec.Code, m
}

func TestHealthAndInfo(t *testing.T) {
	h := newServer(nil).routes()
	if c, _ := get(t, h, "/health"); c != 200 {
		t.Fatal(c)
	}
	c, m := get(t, h, "/api/info")
	if c != 200 || m["gateway"] != false || len(m["samples"].([]any)) != 5 {
		t.Fatalf("%d %v", c, m)
	}
}

func TestPipelineEndpointBothModes(t *testing.T) {
	_, m := get(t, newServer(nil).routes(), "/api/pipeline")
	c, w := m["checkpoint"].(map[string]any), m["whole_asset"].(map[string]any)
	if c["wasted_cost_usd"].(float64) >= w["wasted_cost_usd"].(float64) {
		t.Fatalf("%v %v", c["wasted_cost_usd"], w["wasted_cost_usd"])
	}
}

func TestSearchScopedToTenant(t *testing.T) {
	h := newServer(nil).routes()
	_, m := get(t, h, "/api/search?tenant=clinic&mode=hybrid%2Brerank&q=forklift+tires")
	for _, x := range m["hits"].([]any) {
		if id := x.(map[string]any)["id"].(string); id < "v06" {
			t.Fatalf("leaked %s", id)
		}
	}
	if c, _ := get(t, h, "/api/search?tenant=nope&q=x"); c != 400 {
		t.Fatal(c)
	}
}

func TestAskGuidedPathsWithoutGateway(t *testing.T) {
	h := newServer(nil).routes()
	for _, tc := range []struct {
		tenant, q string
		abstain   bool
	}{{"warehouse", "how do I check the forklift tires", false}, {"clinic", "how do I check the forklift tires", true}} {
		rec := httptest.NewRecorder()
		h.ServeHTTP(rec, httptest.NewRequest("POST", "/api/ask", strings.NewReader(`{"tenant":"`+tc.tenant+`","q":"`+tc.q+`"}`)))
		var m map[string]any
		_ = json.Unmarshal(rec.Body.Bytes(), &m)
		if rec.Code != 200 || m["abstained"] != tc.abstain {
			t.Fatalf("%s: %d %v", tc.tenant, rec.Code, m)
		}
	}
}

func TestAskRejectsBadInput(t *testing.T) {
	rec := httptest.NewRecorder()
	newServer(nil).routes().ServeHTTP(rec, httptest.NewRequest("POST", "/api/ask", strings.NewReader(`{"tenant":"x","q":"hi"}`)))
	if rec.Code != 400 {
		t.Fatal(rec.Code)
	}
}
