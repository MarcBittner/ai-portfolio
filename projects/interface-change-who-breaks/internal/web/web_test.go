package web

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"interfacechange/internal/lab"
)

func TestChoicesHealthAndRefusals(t *testing.T) {
	l, err := lab.New("../../protos", t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	h := Handler(l)
	for _, c := range []struct {
		method, path string
		status       int
		body         string
	}{
		{"GET", "/health", http.StatusOK, "ok"},
		{"GET", "/", http.StatusOK, "Which teams break?"},
		{"GET", "/api/changes", http.StatusOK, "Rename a field"},
		{"POST", "/api/try?change=current", http.StatusUnprocessableEntity, "not one of the choices"},
		{"POST", "/api/try?change=../v1", http.StatusUnprocessableEntity, "not one of the choices"},
		{"POST", "/api/safe?change=new_field", http.StatusUnprocessableEntity, "not one of the choices"},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, nil))
		if w.Code != c.status || !strings.Contains(w.Body.String(), c.body) {
			t.Errorf("%s %s: %d %s", c.method, c.path, w.Code, w.Body.String())
		}
	}
}
