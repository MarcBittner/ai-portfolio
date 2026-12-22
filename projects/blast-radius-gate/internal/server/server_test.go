package server_test

import (
	"net/http/httptest"
	"strings"
	"testing"

	"blastgate/internal/server"
)

func TestRoutes(t *testing.T) {
	h, err := server.New()
	if err != nil {
		t.Fatal(err)
	}
	for _, c := range []struct {
		method, path, body, want string
		code                     int
	}{
		{"GET", "/health", "", `"ok"`, 200},
		{"GET", "/", "", "Blast radius gate", 200},
		{"GET", "/api/changes", "", "ci-debug", 200},
		{"GET", "/api/changes/ci-debug-fix/files", "", "smoke_test.tf", 200},
		{"GET", "/api/plans/nope", "", "unknown plan", 404},
		{"POST", "/api/evaluate", `{"change":"ci-debug"}`, `"verdict":"block"`, 200},
		{"POST", "/api/evaluate", `{"change":"../base"}`, "unknown change", 404},
		{"POST", "/api/evaluate", `{"plan":{}}`, "resource_changes", 422},
		{"POST", "/api/evaluate", `{`, "not JSON", 400},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.code || !strings.Contains(w.Body.String(), c.want) {
			t.Errorf("%s %s: %d %.200s", c.method, c.path, w.Code, w.Body.String())
		}
	}
}
