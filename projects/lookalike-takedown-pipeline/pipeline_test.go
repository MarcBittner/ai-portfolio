package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func source(p *Pipeline, id string) Source {
	for _, s := range p.State().Sources {
		if s.ID == id {
			return s
		}
	}
	return Source{}
}

func find(p *Pipeline, key string) *Case {
	for _, c := range p.State().Cases {
		if c.Key == key {
			return &c
		}
	}
	return nil
}

func TestSpellingsOfOneDomainMakeOneCase(t *testing.T) {
	p := NewPipeline()
	c := find(p, "harb0rcu-login.com")
	if c == nil || len(c.Sightings) != 2 {
		t.Fatalf("want one case seen by two sources, got %+v", c)
	}
	if c.State != "needs approval" {
		t.Fatalf("state %q", c.State)
	}
}

func TestOfficialSitesAreNeverCases(t *testing.T) {
	p := NewPipeline()
	p.RunCycle()
	for _, k := range []string{"online.harborcu.com", "@harborcu", "gardenclubweekly.org"} {
		if find(p, k) != nil {
			t.Errorf("%s must not be a case", k)
		}
	}
}

func TestLookalikeCharactersScore(t *testing.T) {
	for _, k := range []string{"hаrborcu.com", "harbrocu.com", "harb0rcu.net"} {
		if n, _ := score(k, 30, nil); n < reviewScore {
			t.Errorf("%q scored %d", k, n)
		}
	}
}

func TestOutageLosesNothingAndRecoveryAddsNoRepeats(t *testing.T) {
	broken, healthy := NewPipeline(), NewPipeline()
	if err := broken.SetDown("certs", true); err != nil {
		t.Fatal(err)
	}
	before := source(broken, "certs").Cursor
	for i := 0; i < 3; i++ {
		broken.RunCycle()
		healthy.RunCycle()
	}
	s := source(broken, "certs")
	if s.Cursor != before || s.Waiting != 12 || !strings.HasPrefix(s.Status, "paused") {
		t.Fatalf("during outage: %+v", s)
	}
	calls := s.Calls
	broken.RunCycle()
	healthy.RunCycle()
	if got := source(broken, "certs").Calls - calls; got != 1 {
		t.Fatalf("an open breaker must probe once, made %d calls", got)
	}
	broken.SetDown("certs", false)
	for i := 0; i < 3; i++ {
		broken.RunCycle()
		healthy.RunCycle()
	}
	a, b := broken.State(), healthy.State()
	if len(a.Cases) != len(b.Cases) || a.Ignored != b.Ignored {
		t.Fatalf("after recovery %d cases and %d ignored, without outage %d and %d", len(a.Cases), a.Ignored, len(b.Cases), b.Ignored)
	}
	if source(broken, "certs").Waiting != 0 {
		t.Fatal("backlog not cleared")
	}
}

func TestBudgetIsNeverExceeded(t *testing.T) {
	p := NewPipeline()
	if err := p.SetBudget(30); err != nil {
		t.Fatal(err)
	}
	p.SetDown("domains", true)
	for i := 0; i < 5; i++ {
		spent := 0
		for _, s := range p.State().Sources {
			spent -= s.SpentCents
		}
		p.RunCycle()
		for _, s := range p.State().Sources {
			spent += s.SpentCents
		}
		if spent > 30 {
			t.Fatalf("spent %d cents of 30", spent)
		}
	}
}

func TestBadRecordsAreKeptAside(t *testing.T) {
	p := NewPipeline()
	p.RunCycle()
	r := p.State().Rejected
	if len(r) == 0 || r[0].Reason == "" {
		t.Fatalf("rejected: %+v", r)
	}
}

func TestDecisionsStick(t *testing.T) {
	p := NewPipeline()
	if err := p.Decide("harb0rcu-login.com", "dismiss"); err != nil {
		t.Fatal(err)
	}
	p.RunCycle()
	p.RunCycle()
	if c := find(p, "harb0rcu-login.com"); c.State != "dismissed" {
		t.Fatalf("reopened as %q", c.State)
	}
	if p.Decide("harb0rcu-login.com", "approve") == nil {
		t.Fatal("a closed case must not be approved")
	}
}

func TestHTTP(t *testing.T) {
	h := handler(NewPipeline())
	do := func(method, path, body string) *httptest.ResponseRecorder {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		return w
	}
	for _, c := range []struct {
		method, path, body string
		want               int
	}{
		{"GET", "/health", "", http.StatusOK},
		{"GET", "/", "", http.StatusOK},
		{"POST", "/api/cycle", "", http.StatusOK},
		{"POST", "/api/sources/nope/outage", `{"down":true}`, http.StatusNotFound},
		{"POST", "/api/budget", `{"cents":-1}`, http.StatusConflict},
		{"POST", "/api/budget", `x`, http.StatusBadRequest},
		{"POST", "/api/cases/decision", `{"key":"harb0rcu-login.com","action":"approve"}`, http.StatusOK},
	} {
		if got := do(c.method, c.path, c.body).Code; got != c.want {
			t.Errorf("%s %s: %d, want %d", c.method, c.path, got, c.want)
		}
	}
	if !strings.Contains(do("GET", "/api/state", "").Body.String(), "Impersonation of Harbor Credit Union") {
		t.Error("approved case has no report")
	}
}
