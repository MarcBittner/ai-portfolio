package server

import (
	"net/http/httptest"
	"strings"
	"testing"

	"github.com/MarcBittner/ai-portfolio/projects/shared-phi-log-masking-service/internal/mask"
)

func TestRoutes(t *testing.T) {
	h := New(mask.New([]byte("k")))
	for _, c := range []struct {
		method, path, body string
		status             int
		contains           string
	}{
		{"GET", "/health", "", 200, "ok"},
		{"GET", "/", "", 200, "Mask lines"},
		{"GET", "/design", "", 200, "Design"},
		{"POST", "/v1/mask", `{"team":"eligibility-api","lines":["mbi=3GH5TU7WY22"]}`, 200, "mbi=[MBI]"},
		{"POST", "/v1/mask", `{"team":"nobody","lines":[]}`, 404, "unknown team"},
		{"POST", "/v1/mask", `not json`, 400, "JSON"},
		{"POST", "/v1/review", `{"team":"eligibility-api","proposed":{"detect":["ssn"]}}`, 200, `"verdict":"block"`},
	} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.status || !strings.Contains(w.Body.String(), c.contains) {
			t.Errorf("%s %s: %d %s", c.method, c.path, w.Code, w.Body.String())
		}
	}
}
