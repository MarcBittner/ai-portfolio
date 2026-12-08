package main

import (
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"

	"costguard/internal/guard"
)

func do(s *server, method, path, viewer string, form url.Values) *httptest.ResponseRecorder {
	var body *strings.Reader
	if form != nil {
		body = strings.NewReader(form.Encode())
	} else {
		body = strings.NewReader("")
	}
	r := httptest.NewRequest(method, path, body)
	if form != nil {
		r.Header.Set("content-type", "application/x-www-form-urlencoded")
	}
	if viewer != "" {
		r.AddCookie(&http.Cookie{Name: "viewer", Value: viewer})
	}
	w := httptest.NewRecorder()
	s.ServeHTTP(w, r)
	return w
}

func TestPages(t *testing.T) {
	s := newServer(guard.New(), nil)
	for _, p := range []string{"/", "/findings", "/finding/idle-ml-research", "/requests", "/eval", "/audit", "/health"} {
		if w := do(s, "GET", p, "", nil); w.Code != 200 {
			t.Errorf("%s: %d", p, w.Code)
		}
	}
	if w := do(s, "GET", "/finding/nope", "", nil); w.Code != 404 {
		t.Errorf("missing finding: %d", w.Code)
	}
}

func TestTenantIsolation(t *testing.T) {
	s := newServer(guard.New(), nil)
	if w := do(s, "GET", "/finding/idle-ml-research", "payments", nil); w.Code != 403 {
		t.Errorf("cross-team finding: %d", w.Code)
	}
	if w := do(s, "POST", "/finding/idle-ml-research/approve", "payments", nil); w.Code != 403 {
		t.Errorf("cross-team approve: %d", w.Code)
	}
	if w := do(s, "GET", "/api/draft?finding=idle-ml-research", "payments", nil); w.Code != 403 {
		t.Errorf("cross-team draft: %d", w.Code)
	}
	if w := do(s, "GET", "/audit", "payments", nil); w.Code != 403 {
		t.Errorf("audit: %d", w.Code)
	}
	w := do(s, "GET", "/findings", "payments", nil)
	if strings.Contains(w.Body.String(), "idle-ml-research") {
		t.Error("list leaks another team's finding")
	}
	w = do(s, "POST", "/requests", "payments", url.Values{"text": {"ml-research needs 2 m6i.xlarge for 2 days"}})
	if w.Code != 403 {
		t.Errorf("cross-team request: %d", w.Code)
	}
	if w := do(s, "GET", "/", "payments", nil); strings.Contains(w.Body.String(), "ml-research</td>") {
		t.Error("overview leaks another team's budget")
	}
}

func TestRequestFlow(t *testing.T) {
	s := newServer(guard.New(), nil)
	w := do(s, "POST", "/requests", "", url.Values{"text": {"Add 4 g5.2xlarge for 10 days for ml-research"}})
	if w.Code != 303 {
		t.Fatalf("submit: %d", w.Code)
	}
	body := do(s, "GET", "/requests", "", nil).Body.String()
	if !strings.Contains(body, "deny") || !strings.Contains(body, "Read by the rules parser") {
		t.Errorf("decision not shown: %s", body)
	}
	w = do(s, "POST", "/requests", "", url.Values{"text": {"gibberish"}})
	if loc := w.Header().Get("Location"); !strings.Contains(loc, "err=") {
		t.Errorf("unreadable request: %s", loc)
	}
}

func TestApplyFlowRefusals(t *testing.T) {
	s := newServer(guard.New(), nil)
	w := do(s, "POST", "/finding/orphan-platform/apply", "", nil)
	if loc := w.Header().Get("Location"); !strings.Contains(loc, "Refused") {
		t.Errorf("apply before approve: %s", loc)
	}
	do(s, "POST", "/finding/orphan-platform/approve", "", nil)
	w = do(s, "POST", "/finding/orphan-platform/apply", "", nil)
	if loc := w.Header().Get("Location"); strings.Contains(loc, "Refused") {
		t.Errorf("apply after approve: %s", loc)
	}
}
