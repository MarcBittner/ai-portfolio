package web

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func call(method, path, body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	Handler().ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w
}

func TestRoutes(t *testing.T) {
	for _, path := range []string{"/health", "/", "/api/options", "/api/source", "/app.js"} {
		if w := call(http.MethodGet, path, ""); w.Code != http.StatusOK {
			t.Errorf("GET %s = %d", path, w.Code)
		}
	}
	w := call(http.MethodPost, "/api/runs", `{"audience":"lapsed","destination":"dsp","worker":"reviewed","timeout":true}`)
	if w.Code != http.StatusOK || !strings.Contains(w.Body.String(), `"checks"`) {
		t.Errorf("run = %d %s", w.Code, w.Body)
	}
	for _, bad := range []string{"{", `{"audience":"nope"}`} {
		if w := call(http.MethodPost, "/api/runs", bad); w.Code != http.StatusBadRequest {
			t.Errorf("%q = %d", bad, w.Code)
		}
	}
}
