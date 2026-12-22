package web

import (
	"net/http/httptest"
	"strings"
	"testing"
)

func TestRoutes(t *testing.T) {
	h := Handler()
	for _, c := range []struct {
		method, path, body string
		status             int
		want               string
	}{
		{"GET", "/health", "", 200, `"ok"`},
		{"GET", "/", "", 200, "Recovery standard desk"},
		{"POST", "/api/evaluate", `{"fixes":["aks-lending:second-site"]}`, 200, `"closed":true`},
		{"POST", "/api/evaluate", `x`, 400, "bad request"},
		{"POST", "/api/plan", `{}`, 400, "resource_changes"},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.status || !strings.Contains(w.Body.String(), c.want) {
			t.Errorf("%s %s: %d %.200s", c.method, c.path, w.Code, w.Body)
		}
	}
}
