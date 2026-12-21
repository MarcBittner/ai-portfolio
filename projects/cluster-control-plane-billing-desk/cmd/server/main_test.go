package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func do(h http.Handler, method, path, body string, hdr map[string]string) *httptest.ResponseRecorder {
	r := httptest.NewRequest(method, path, strings.NewReader(body))
	for k, v := range hdr {
		r.Header.Set(k, v)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w
}

func TestStatusCodes(t *testing.T) {
	h := newHandler()
	s := map[string]string{"X-Session": "sess-a"}
	body := `{"name":"vector-eu","region":"eu-west-1","size":"small"}`
	k := map[string]string{"X-Session": "sess-a", "Idempotency-Key": "abc"}
	if w := do(h, "POST", "/api/v1/clusters", body, k); w.Code != 201 {
		t.Fatalf("create %d", w.Code)
	}
	if w := do(h, "POST", "/api/v1/clusters", body, k); w.Code != 200 || w.Header().Get("Idempotent-Replay") != "true" {
		t.Fatalf("replay %d %v", w.Code, w.Header())
	}
	if w := do(h, "POST", "/api/v1/clusters", strings.Replace(body, "small", "large", 1), k); w.Code != 409 {
		t.Fatalf("conflict %d", w.Code)
	}
	if w := do(h, "POST", "/api/v1/clusters", body, s); w.Code != 422 {
		t.Fatalf("missing key %d", w.Code)
	}
	if w := do(h, "POST", "/api/v1/promotions", `{"stage":"prod","freight":"f-2"}`, s); w.Code != 412 {
		t.Fatalf("gate %d", w.Code)
	}
	if w := do(h, "POST", "/api/v1/clusters/c-9/size", `{"size":"small"}`, s); w.Code != 404 {
		t.Fatalf("missing %d", w.Code)
	}
}

func TestSessionsIsolated(t *testing.T) {
	h := newHandler()
	do(h, "POST", "/api/v1/tick", "", map[string]string{"X-Session": "sess-a"})
	w := do(h, "GET", "/api/v1/state", "", map[string]string{"X-Session": "sess-b"})
	if !strings.Contains(w.Body.String(), `"tick":0`) {
		t.Fatalf("session b must not see a's clock: %s", w.Body.String())
	}
}

func TestHealthAndPage(t *testing.T) {
	h := newHandler()
	if w := do(h, "GET", "/health", "", nil); w.Code != 200 {
		t.Fatal(w.Code)
	}
	if w := do(h, "GET", "/", "", nil); w.Code != 200 || !strings.Contains(w.Body.String(), "Control plane") {
		t.Fatal("index page missing")
	}
}
