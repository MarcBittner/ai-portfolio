package main

import (
	"net/http/httptest"
	"strings"
	"testing"
)

func TestRoutes(t *testing.T) {
	h := routes()
	for _, c := range []struct {
		method, path, body string
		code               int
		want               string
	}{
		{"GET", "/health", "", 200, `"ok"`},
		{"GET", "/", "", 200, "Service takeover roadmap"},
		{"GET", "/api/setup", "", 200, `"agreed"`},
		{"POST", "/api/plan", `{}`, 200, `"headline"`},
		{"POST", "/api/plan", `{"regionLaunch":true}`, 200, "moves later"},
		{"POST", "/api/plan", `{"featureShare":99}`, 422, "featureShare"},
		{"POST", "/api/plan", `nope`, 400, "bad request"},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.code || !strings.Contains(w.Body.String(), c.want) {
			t.Errorf("%s %s %q: %d %.200s", c.method, c.path, c.body, w.Code, w.Body.String())
		}
	}
}
