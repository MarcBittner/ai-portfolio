package web

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"corehours/internal/plan"
)

func call(method, path, body string) *httptest.ResponseRecorder {
	w := httptest.NewRecorder()
	Handler().ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
	return w
}

func TestPlanRoundTrip(t *testing.T) {
	body, _ := json.Marshal(plan.Sample())
	w := call(http.MethodPost, "/api/plan", string(body))
	if w.Code != 200 || !strings.Contains(w.Body.String(), "HOW WE WORK") {
		t.Fatalf("%d %s", w.Code, w.Body.String())
	}
}

func TestPlanRefusesBadInput(t *testing.T) {
	for _, body := range []string{"nonsense", `{"today":{"mars":1}}`} {
		if w := call(http.MethodPost, "/api/plan", body); w.Code != 400 || !strings.Contains(w.Body.String(), `"field"`) {
			t.Errorf("%s: %d %s", body, w.Code, w.Body.String())
		}
	}
}

func TestPageAndHealth(t *testing.T) {
	for _, p := range []string{"/", "/app.js", "/app.css", "/health", "/api/sample"} {
		if w := call(http.MethodGet, p, ""); w.Code != 200 {
			t.Errorf("%s: %d", p, w.Code)
		}
	}
}
