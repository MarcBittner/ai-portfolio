package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"strings"
	"testing"
)

func setup(t *testing.T) (*Store, context.Context) {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Skip("DATABASE_URL not set")
	}
	ctx := context.Background()
	s, err := Open(ctx, url)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.db.Close)
	if err := s.Reset(ctx); err != nil {
		t.Fatal(err)
	}
	return s, ctx
}

func state(t *testing.T, s *Store, req string) string {
	t.Helper()
	g, err := s.Graph(context.Background())
	if err != nil {
		t.Fatal(err)
	}
	return g.Status(req).State
}

func publish(t *testing.T, s *Store, key string, value float64) {
	t.Helper()
	if _, err := s.Publish(context.Background(), "test", Restricted, key, value, "n"); err != nil {
		t.Fatal(err)
	}
}

func TestChangeUpstreamMakesEvidenceStaleUntilRerun(t *testing.T) {
	s, _ := setup(t)
	if got := state(t, s, "REQ-1"); got != "verified" {
		t.Fatal(got)
	}
	if got := state(t, s, "REQ-3"); got != "no-evidence" {
		t.Fatal(got)
	}
	publish(t, s, "MOD-1", 3.2)
	for _, r := range []string{"REQ-1", "REQ-2", "REQ-4"} {
		if got := state(t, s, r); got != "stale" {
			t.Fatal(r, got)
		}
	}
	publish(t, s, "SIM-1", 11.1)
	if got := state(t, s, "REQ-1"); got != "verified" {
		t.Fatal(got)
	}
	publish(t, s, "REQ-1", 11)
	publish(t, s, "SIM-1", 11.1)
	if got := state(t, s, "REQ-1"); got != "failed" {
		t.Fatal(got)
	}
}

func TestLineageAndHashes(t *testing.T) {
	s, ctx := setup(t)
	g, err := s.Graph(ctx)
	if err != nil {
		t.Fatal(err)
	}
	lineage, err := s.Lineage(ctx, g.Items["SIM-1"].Latest.ID)
	if err != nil {
		t.Fatal(err)
	}
	if strings.Join(lineage, ",") != "SIM-1 v1,MOD-1 v1,REQ-1 v1" {
		t.Fatal(lineage)
	}
	if bad := g.Verify(); len(bad) != 0 {
		t.Fatal(bad)
	}
	if _, err := s.db.Exec(ctx, "UPDATE versions SET value = 9 WHERE key = 'MOD-1'"); err != nil {
		t.Fatal(err)
	}
	g, _ = s.Graph(ctx)
	if bad := g.Verify(); len(bad) != 1 || bad[0] != "MOD-1 v1" {
		t.Fatal(bad)
	}
}

func TestAuditChainDetectsEdits(t *testing.T) {
	s, ctx := setup(t)
	publish(t, s, "MOD-1", 3.2)
	e, err := s.Audit(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if brokenAt(e) != 0 {
		t.Fatal("fresh chain reported broken")
	}
	e[0].Actor = "someone else"
	if brokenAt(e) != 1 {
		t.Fatal("edit not detected")
	}
}

func TestAgentClaims(t *testing.T) {
	s, ctx := setup(t)
	check := func(claim string, level int) string {
		g, err := s.Graph(ctx)
		if err != nil {
			t.Fatal(err)
		}
		return g.CheckClaim(claim, level).Verdict
	}
	cases := []struct {
		claim string
		level int
		want  string
	}{
		{"REQ-1 is verified by SIM-1", Controlled, "supported"},
		{"REQ-1 is verified: deflection is 8 mm", Controlled, "unsupported"},
		{"REQ-1 is verified by SIM-9", Controlled, "unknown"},
		{"REQ-1 is verified by TEST-2", Controlled, "unsupported"},
		{"REQ-3 is verified", Controlled, "unsupported"},
		{"REQ-4 is verified by TEST-4", Controlled, "unknown"},
		{"REQ-1 is verified by SIM-1 v7", Controlled, "unsupported"},
		{"REQ-1 is verified", Public, "unknown"},
	}
	for _, c := range cases {
		if got := check(c.claim, c.level); got != c.want {
			t.Error(c.claim, got, "want", c.want)
		}
	}
	publish(t, s, "MOD-1", 3.2)
	if got := check("REQ-1 is verified by SIM-1", Controlled); got != "stale" {
		t.Fatal(got)
	}
	g, err := s.Graph(ctx)
	if err != nil {
		t.Fatal(err)
	}
	if why := g.CheckClaim("REQ-2 is verified", Public).Reason; strings.Contains(why, "MOD-1") {
		t.Fatal("leaked", why)
	}
	publish(t, s, "SIM-1", 11.1)
	if got := check("REQ-1 is verified by SIM-1 v1", Controlled); got != "stale" {
		t.Fatal(got)
	}
}

func TestAccessLevelsOverHTTP(t *testing.T) {
	s, _ := setup(t)
	h := Handler(s)
	do := func(method, path, body string) (int, string) {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w.Code, w.Body.String()
	}
	for _, path := range []string{"/api/thread?role=outside", "/api/items/REQ-2?role=outside", "/api/items/TEST-2?role=outside", "/api/audit?role=outside"} {
		code, body := do("GET", path, "")
		if code != http.StatusOK || !json.Valid([]byte(body)) {
			t.Fatal(path, code, body)
		}
		for _, secret := range []string{"Wing tip", "Fatigue", "spar CAD", "MOD-1 v", "26000", "10.4"} {
			if strings.Contains(body, secret) {
				t.Error(path, "leaked", secret)
			}
		}
	}
	if code, _ := do("GET", "/api/items/REQ-4?role=supplier", ""); code != http.StatusNotFound {
		t.Fatal(code)
	}
	if code, _ := do("POST", "/api/items/MOD-1/versions?role=outside", `{"value":1}`); code != http.StatusConflict {
		t.Fatal(code)
	}
	if code, _ := do("POST", "/api/items/MOD-1/versions?role=supplier", `{"value":-1}`); code != http.StatusUnprocessableEntity {
		t.Fatal(code)
	}
	if code, _ := do("POST", "/api/items/MOD-1/versions?role=supplier", `{"value":3.2}`); code != http.StatusCreated {
		t.Fatal(code)
	}
}
