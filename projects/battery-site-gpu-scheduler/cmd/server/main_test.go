package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"sitegrid/internal/fleet"
)

func TestSessionsAreSeparateAndErrorsAreReadable(t *testing.T) {
	s := &server{sessions: map[string]*fleet.World{}}
	h := s.handler()
	call := func(method, path, body string, c *http.Cookie) *httptest.ResponseRecorder {
		r := httptest.NewRequest(method, path, strings.NewReader(body))
		if c != nil {
			r.AddCookie(c)
		}
		w := httptest.NewRecorder()
		h.ServeHTTP(w, r)
		return w
	}
	first := call("GET", "/api/state", "", nil)
	a := first.Result().Cookies()[0]
	call("POST", "/api/advance", "{}", a)
	if got := call("GET", "/api/state", "", a).Body.String(); !strings.Contains(got, `"hour":15`) {
		t.Fatal("advance did not stick to the session")
	}
	if got := call("GET", "/api/state", "", nil).Body.String(); !strings.Contains(got, `"hour":14`) {
		t.Fatal("a new visitor saw another visitor's clock")
	}
	if w := call("POST", "/api/jobs", `{"gpus":0}`, a); w.Code != 422 || !strings.Contains(w.Body.String(), "pick a tenant") {
		t.Fatalf("got %d %s", w.Code, w.Body)
	}
	if w := call("GET", "/metrics", "", a); !strings.Contains(w.Body.String(), `site_up{site="cold"} 1.00`) {
		t.Fatal("metrics missing")
	}
}
