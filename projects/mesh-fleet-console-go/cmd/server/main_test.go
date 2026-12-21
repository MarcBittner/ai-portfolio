package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func do(h http.Handler, method, path, body string, hdr map[string]string) *httptest.ResponseRecorder {
	req := httptest.NewRequest(method, path, strings.NewReader(body))
	for k, v := range hdr {
		req.Header.Set(k, v)
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, req)
	return w
}

func TestCreateReplayAndSessions(t *testing.T) {
	h := newMux()
	s1 := map[string]string{"X-Session": "session-one", "Idempotency-Key": "abc"}
	if w := do(h, "POST", "/api/v1/peers", `{"name":"depot-gw","site":"denver"}`, s1); w.Code != 201 {
		t.Fatalf("create: %d %s", w.Code, w.Body)
	}
	w := do(h, "POST", "/api/v1/peers", `{"name":"depot-gw","site":"denver"}`, s1)
	if w.Code != 200 || w.Header().Get("Idempotent-Replay") != "true" {
		t.Fatalf("replay: %d %v", w.Code, w.Header())
	}
	if w := do(h, "POST", "/api/v1/peers", `{"name":"x-gw","site":"denver"}`, s1); w.Code != 409 {
		t.Fatalf("key reuse with new body: %d", w.Code)
	}
	other := do(h, "GET", "/api/v1/network", "", map[string]string{"X-Session": "session-two"})
	if strings.Contains(other.Body.String(), "depot-gw") {
		t.Fatalf("sessions leak into each other")
	}
}

func TestErrorsAndHealth(t *testing.T) {
	h := newMux()
	if w := do(h, "GET", "/health", "", nil); w.Code != 200 {
		t.Fatal("health")
	}
	if w := do(h, "POST", "/api/v1/peers", `{"name":"BAD","site":"x"}`, nil); w.Code != 422 {
		t.Fatalf("validation: %d", w.Code)
	}
	if w := do(h, "POST", "/api/v1/peers/p99/state", `{"state":"down"}`, nil); w.Code != 404 {
		t.Fatalf("unknown peer: %d", w.Code)
	}
	if w := do(h, "POST", "/api/v1/requirements", `{"text":"hi"}`, nil); w.Code != 422 {
		t.Fatalf("short requirement: %d", w.Code)
	}
	if w := do(h, "GET", "/", "", nil); w.Code != 200 || !strings.Contains(w.Body.String(), "Mesh fleet console") {
		t.Fatalf("index: %d", w.Code)
	}
}
