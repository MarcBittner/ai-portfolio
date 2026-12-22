package web

import (
	"net/http/httptest"
	"strings"
	"testing"
	"time"

	"releasetrust/internal/trust"
)

func TestRoutes(t *testing.T) {
	s, err := trust.NewSigner()
	if err != nil {
		t.Fatal(err)
	}
	h := Handler(trust.NewEngine(s, time.Now))
	for _, c := range []struct {
		method, path, body string
		code               int
		want               string
	}{
		{"GET", "/", "", 200, "Can this release go out"},
		{"GET", "/health", "", 200, "ok"},
		{"GET", "/api/releases", "", 200, "site-assistant"},
		{"POST", "/api/evaluate", `{"release":"field-sync"}`, 200, `"verdict":"ship"`},
		{"POST", "/api/evaluate", `{"release":"x"}`, 422, "unknown release"},
		{"POST", "/api/evaluate", `{`, 400, "bad request"},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.code || !strings.Contains(w.Body.String(), c.want) {
			t.Errorf("%s %s: %d %.200s", c.method, c.path, w.Code, w.Body.String())
		}
	}
}
