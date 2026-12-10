package server

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func do(h http.Handler, method, path, body string, headers ...string) *httptest.ResponseRecorder {
	r := httptest.NewRequest(method, path, strings.NewReader(body))
	for i := 0; i+1 < len(headers); i += 2 {
		r.Header.Set(headers[i], headers[i+1])
	}
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w
}

func TestEdgeUsesLastForwardedAddress(t *testing.T) {
	h := New(nil, nil)
	w := do(h, "GET", "/site/news/x", "", "user-agent", "ExampleTrainBot/1.0", "x-forwarded-for", "192.0.2.1, 8.8.8.8")
	if w.Code != 403 {
		t.Fatalf("%d %s", w.Code, w.Body)
	}
	w = do(h, "GET", "/site/news/x", "", "user-agent", "curl/8.0")
	if w.Code != 402 || w.Header().Get("x-price-micro-usd") != "4000" {
		t.Fatalf("%d %s", w.Code, w.Body)
	}
}

func TestNothingIsBilledBeforeApproval(t *testing.T) {
	h := New(nil, nil)
	req := `{"session":"s","id":"1","path":"/news/x","user_agent":"NimbusFetcher/0.3 (answers user questions)","ip":"203.0.113.200"}`
	if w := do(h, "POST", "/api/approve", req); w.Code != 409 {
		t.Fatalf("approve without proposal: %d", w.Code)
	}
	if w := do(h, "POST", "/api/request", req); !strings.Contains(w.Body.String(), `"status":402`) {
		t.Fatal(w.Body)
	}
	do(h, "POST", "/api/classify", req)
	if w := do(h, "POST", "/api/approve", req); w.Code != 200 {
		t.Fatalf("approve: %d %s", w.Code, w.Body)
	}
	if w := do(h, "POST", "/api/request", req); !strings.Contains(w.Body.String(), `"charged_micros":4000`) {
		t.Fatal(w.Body)
	}
}
