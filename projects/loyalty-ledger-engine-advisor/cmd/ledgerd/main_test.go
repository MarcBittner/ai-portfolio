package main

import (
	"net/http"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"

	"loyaltyledger/internal/advisor"
)

func srv(t *testing.T) *httptest.Server {
	t.Helper()
	a, err := advisor.New(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	ts := httptest.NewServer(newServer(a, nil))
	t.Cleanup(func() { ts.Close(); a.Close() })
	return ts
}

func get(t *testing.T, u string) (int, string) {
	t.Helper()
	r, err := http.Get(u)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Body.Close()
	var sb strings.Builder
	buf := make([]byte, 4096)
	for {
		n, err := r.Body.Read(buf)
		sb.Write(buf[:n])
		if err != nil {
			break
		}
	}
	return r.StatusCode, sb.String()
}

func post(t *testing.T, base, path string) string {
	t.Helper()
	c := &http.Client{CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	r, err := c.PostForm(base+path, url.Values{})
	if err != nil {
		t.Fatal(err)
	}
	r.Body.Close()
	loc, _ := url.Parse(r.Header.Get("Location"))
	return loc.Query().Get("msg")
}

func TestPagesAndHealth(t *testing.T) {
	ts := srv(t)
	for _, p := range []string{"/health", "/", "/analysis", "/capacity", "/eval", "/audit", "/finding/duplicate_earn-2211", "/static/app.js", "/static/app.css"} {
		if code, _ := get(t, ts.URL+p); code != 200 {
			t.Errorf("%s: %d", p, code)
		}
	}
	if code, _ := get(t, ts.URL+"/finding/nope"); code != 404 {
		t.Errorf("unknown finding: %d", code)
	}
	if code, _ := get(t, ts.URL+"/static/home.html"); code != 404 {
		t.Errorf("templates must not be served: %d", code)
	}
	_, body := get(t, ts.URL+"/analysis")
	if !strings.Contains(body, "BLOCKED") || strings.Count(body, "/finding/") != 5 {
		t.Error("analysis page should list five findings, one blocked")
	}
}

func TestApplyFlowOverHTTP(t *testing.T) {
	ts := srv(t)
	id := "/finding/duplicate_earn-2211"
	if msg := post(t, ts.URL, id+"/apply"); !strings.HasPrefix(msg, "Refused") {
		t.Fatalf("apply before approve: %q", msg)
	}
	if msg := post(t, ts.URL, id+"/approve"); !strings.HasPrefix(msg, "Approved") {
		t.Fatalf("approve: %q", msg)
	}
	if msg := post(t, ts.URL, id+"/apply"); !strings.HasPrefix(msg, "Applied") {
		t.Fatalf("apply: %q", msg)
	}
	if msg := post(t, ts.URL, "/finding/tier_mismatch-cohort/approve"); !strings.Contains(msg, "blast-radius") {
		t.Fatalf("blocked approve: %q", msg)
	}
	_, audit := get(t, ts.URL+"/audit")
	for _, w := range []string{"apply-refused", "approve", "approve-refused"} {
		if !strings.Contains(audit, w) {
			t.Errorf("audit lacks %s", w)
		}
	}
}

func TestExplainWithoutGatewayIsLabelled(t *testing.T) {
	ts := srv(t)
	_, body := get(t, ts.URL+"/api/explain?finding=duplicate_earn-2211")
	if !strings.Contains(body, `"Source":"template"`) || !strings.Contains(body, "No model gateway") {
		t.Fatal(body)
	}
}
