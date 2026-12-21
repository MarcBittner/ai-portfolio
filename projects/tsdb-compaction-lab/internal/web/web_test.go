package web

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func get(t *testing.T, h http.Handler, method, url string) (int, map[string]any) {
	t.Helper()
	rec := httptest.NewRecorder()
	h.ServeHTTP(rec, httptest.NewRequest(method, url, nil))
	var out map[string]any
	json.Unmarshal(rec.Body.Bytes(), &out)
	return rec.Code, out
}

func TestGuidedPath(t *testing.T) {
	h := New().Handler()
	if c, _ := get(t, h, "GET", "/health"); c != 200 {
		t.Fatal("health")
	}
	if c, o := get(t, h, "POST", "/api/probe/leak"); c != 400 || o["error"] == nil {
		t.Fatalf("probe before load must fail clearly: %d %v", c, o)
	}
	for i := 0; i < 2; i++ {
		get(t, h, "POST", "/api/load?series=2&points=30000")
	}
	_, st := get(t, h, "GET", "/api/state")
	if len(st["segments"].([]any)) < 4 {
		t.Fatalf("expected several level-0 segments, got %v", st["segments"])
	}
	get(t, h, "POST", "/api/modes?leaky_cache=1")
	_, leak := get(t, h, "POST", "/api/probe/leak")
	if leak["cache_entries"].(float64) != 300 {
		t.Fatalf("leak mode must retain every query: %v", leak)
	}
	get(t, h, "POST", "/api/modes?leaky_cache=0")
	_, fixed := get(t, h, "POST", "/api/probe/leak")
	if fixed["cache_entries"].(float64) != 32 {
		t.Fatalf("fixed mode must stay bounded: %v", fixed)
	}
	if c, _ := get(t, h, "GET", "/api/query?from=5&to=1"); c != 400 {
		t.Fatal("bad range must be rejected")
	}
}
