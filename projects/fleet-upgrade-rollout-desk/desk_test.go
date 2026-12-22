package main

import (
	"net/http/httptest"
	"strings"
	"testing"
	"time"
)

func count(d *Desk, status string) (n int) {
	for _, s := range d.svc {
		if s.Status == status {
			n++
		}
	}
	return
}

func TestCampaign(t *testing.T) {
	d := newDesk()
	names := map[string]bool{}
	for _, s := range d.svc {
		if names[s.Name] {
			t.Fatalf("duplicate service %s", s.Name)
		}
		names[s.Name] = true
		if _, _, errs := typeCheck(s.Before, stubV2); s.Kind != "current" && len(errs) > 0 {
			t.Fatalf("%s does not compile on v2: %v", s.Name, errs)
		}
	}
	d.run()
	if got := [3]int{count(d, stReview), count(d, stPerson), count(d, stCurrent)}; got != [3]int{202, 7, 5} {
		t.Fatalf("after run: %v", got)
	}
	d.rollout()
	if count(d, stLive) != 0 {
		t.Fatal("deployed without owner approval")
	}
	d.approve("all", "")
	d.rollout()
	if live, back := count(d, stLive), count(d, stRolled); live != 190 || back != 12 {
		t.Fatalf("after rollout: live %d, rolled back %d", live, back)
	}
	if n := d.repairAll(); n != 12 {
		t.Fatalf("repaired %d", n)
	}
	d.approve("all", "")
	d.rollout()
	if count(d, stLive) != 202 {
		t.Fatalf("live %d", count(d, stLive))
	}
}

func TestThreadsContext(t *testing.T) {
	for _, s := range newFleet() {
		if s.Kind != "thread" {
			continue
		}
		out, notes, err := rewrite(s.Before)
		if err != nil {
			t.Fatal(err)
		}
		if _, ok := verify(s.Before, out); !ok || len(notes) != 1 || !strings.Contains(out, "lookup(ctx, id)") {
			t.Fatalf("bad rewrite:\n%s\n%v", out, notes)
		}
		return
	}
}

func TestChecksRejectBadFixes(t *testing.T) {
	var s *Service
	for _, x := range newFleet() {
		if x.Kind == "retry" {
			s = x
		}
	}
	good := strings.Replace(strings.Replace(s.Before, "RetryForever()", "Retry(3)", 1), "client.Get(", "client.Get(ctx, ", 1)
	if _, ok := verify(s.Before, good); !ok {
		t.Fatal("good fix rejected")
	}
	for _, bad := range []string{s.Before, strings.Replace(good, "Retry(3)", "Retry(1000)", 1), "not go", strings.Replace(good, "\"context\"", "\"context\"\n\t\"os\"", 1)} {
		if _, ok := verify(s.Before, bad); ok {
			t.Fatalf("accepted:\n%s", bad)
		}
	}
}

func TestTokens(t *testing.T) {
	d := newDesk()
	for _, k := range []string{"other-repo", "self-approve", "early-deploy", "expired", "forged"} {
		msg, err := d.misuse(k)
		if err != nil || !strings.HasPrefix(msg, "Refused") {
			t.Fatal(k, msg, err)
		}
	}
	now := time.Now()
	tok, _, _ := d.ids.exchange("a", agentScopes, false, now)
	if err := d.ids.authorize(tok, "pr:open", "a", now); err != nil {
		t.Fatal(err)
	}
}

func TestHTTP(t *testing.T) {
	h := handler(newDesk())
	for _, c := range []struct {
		method, path string
		code         int
	}{{"GET", "/health", 200}, {"GET", "/", 200}, {"POST", "/api/run", 200}, {"GET", "/api/services/billing-ledger", 200}, {"GET", "/api/services/nope", 404}, {"POST", "/api/services/billing-ledger/repair", 409}} {
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(c.method, c.path, nil))
		if w.Code != c.code {
			t.Errorf("%s %s: %d", c.method, c.path, w.Code)
		}
	}
}
