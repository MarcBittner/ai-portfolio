package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"placement/internal/place"
)

func TestAPI(t *testing.T) {
	h := handler(nil)
	call := func(method, path, body string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w
	}
	for _, p := range []string{"/", "/health", "/api/state", "/api/eval"} {
		if w := call(http.MethodGet, p, ""); w.Code != 200 {
			t.Errorf("%s: %d", p, w.Code)
		}
	}
	svc, _ := json.Marshal(place.Samples()[0])
	body := `{"cluster":"gke-usw1","service":` + string(svc) + `}`
	if w := call(http.MethodPost, "/api/place", body); w.Code != 200 || !strings.Contains(w.Body.String(), `"placed":true`) {
		t.Errorf("place: %d %s", w.Code, w.Body)
	}
	if w := call(http.MethodPost, "/api/explain", body); w.Code != 200 || !strings.Contains(w.Body.String(), "1.29") {
		t.Errorf("explain: %d %s", w.Code, w.Body)
	}
	if w := call(http.MethodPost, "/api/drain", `{"cluster":"nope"}`); w.Code != 404 {
		t.Errorf("drain unknown: %d", w.Code)
	}
	if w := call(http.MethodPost, "/api/place", `{"service":{}}`); w.Code != 400 {
		t.Errorf("empty service: %d", w.Code)
	}
}
