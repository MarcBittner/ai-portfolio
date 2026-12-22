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
		status             int
		want               string
	}{
		{"GET", "/health", "", 200, `"ok"`},
		{"GET", "/", "", 200, "Argo CD"},
		{"GET", "/api/lessons", "", 200, "autoscaler"},
		{"POST", "/api/run", `{"lesson":"nope"}`, 422, "unknown question"},
		{"POST", "/api/run", `not json`, 400, "JSON"},
		{"POST", "/api/digest", `{"items":[{"lesson":"prune","source":"you","note":"hi"}]}`, 200, "Pruning"},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.status || !strings.Contains(w.Body.String(), c.want) {
			t.Errorf("%s %s: %d %s", c.method, c.path, w.Code, w.Body.String())
		}
	}
}
