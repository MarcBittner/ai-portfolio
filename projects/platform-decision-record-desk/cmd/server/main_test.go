package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"

	"decisiondesk/internal/advisor"
)

func do(h http.Handler, method, path, body string) *httptest.ResponseRecorder {
	r := httptest.NewRequest(method, path, strings.NewReader(body))
	w := httptest.NewRecorder()
	h.ServeHTTP(w, r)
	return w
}

func TestEndToEnd(t *testing.T) {
	h := newMux(advisor.NewStore())
	if do(h, "GET", "/health", "").Code != 200 || do(h, "GET", "/", "").Code != 200 {
		t.Fatal("health or index")
	}
	if !strings.Contains(do(h, "GET", "/api/catalog", "").Body.String(), "prior-auth-rules") {
		t.Fatal("catalog")
	}
	w := `{"phi":3,"fit":3,"speed":3,"ops":3,"test":3,"undo":3}`
	if c := do(h, "POST", "/api/analyse", `{"scenario":"prior-auth-rules","weights":`+w+`}`).Code; c != 200 {
		t.Fatal(c)
	}
	if c := do(h, "POST", "/api/analyse", `{"scenario":"prior-auth-rules","weights":{"phi":9}}`).Code; c != 422 {
		t.Fatal(c)
	}
	p := do(h, "POST", "/api/decisions", `{"scenario":"prior-auth-rules","author":"ana","chosen":"extend-monolith","weights":`+w+`}`)
	if p.Code != 201 {
		t.Fatal(p.Code, p.Body.String())
	}
	if c := do(h, "POST", "/api/decisions/ADR-001/reviews", `{"reviewer":"bo","role":"architect","verdict":"approve"}`).Code; c != 200 {
		t.Fatal(c)
	}
	if c := do(h, "POST", "/api/decisions/ADR-404/reviews", `{"reviewer":"bo","role":"architect","verdict":"approve"}`).Code; c != 404 {
		t.Fatal(c)
	}
	if b := do(h, "GET", "/api/decisions", "").Body.String(); strings.Contains(b, `"reasons":null`) || strings.Contains(b, `"drift":null`) || strings.Contains(b, `"reviews":null`) {
		t.Fatal("the page iterates these lists: they must be [] not null")
	}
	if !strings.Contains(do(h, "GET", "/api/decisions/ADR-001/adr.md", "").Body.String(), "# ADR-001") {
		t.Fatal("adr")
	}
}
