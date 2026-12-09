package server

import (
	"net/http/httptest"
	"strings"
	"testing"
	"testing/fstest"
)

func TestRoutes(t *testing.T) {
	h := New(nil, fstest.MapFS{"index.html": {Data: []byte("ok")}})
	for _, c := range []struct {
		method, path, body string
		code               int
		want               string
	}{
		{"GET", "/health", "", 200, `"ok"`},
		{"GET", "/api/eval", "", 200, `"pass":true`},
		{"GET", "/api/fleet", "", 200, "payments-api"},
		{"GET", "/api/samples", "", 200, "invented-sha"},
		{"POST", "/api/harden", `{"text":"FROM golang:latest\nCMD [\"x\"]\n"}`, 200, `"kind":"dockerfile"`},
		{"POST", "/api/harden", `{"text":"nope"}`, 422, "error"},
		{"POST", "/api/harden", `{`, 400, "error"},
		{"POST", "/api/gate", `{"before":"FROM a:1\nCMD [\"x\"]","after":"FROM a:1\nRUN id\nCMD [\"x\"]"}`, 200, `"lands":false`},
		{"GET", "/api/attack?id=extra-command", "", 200, `"lands":false`},
		{"GET", "/api/attack?id=x", "", 404, "error"},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.code || !strings.Contains(w.Body.String(), c.want) {
			t.Errorf("%s %s: %d %s", c.method, c.path, w.Code, w.Body)
		}
	}
}
