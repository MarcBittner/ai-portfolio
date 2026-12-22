package trust

import (
	"strings"
	"testing"
	"time"
)

func engine(t *testing.T) Engine {
	t.Helper()
	s, err := NewSigner()
	if err != nil {
		t.Fatal(err)
	}
	return NewEngine(s, func() time.Time { return time.Date(2026, 1, 10, 0, 0, 0, 0, time.UTC) })
}

func eval(t *testing.T, q Request) Result {
	t.Helper()
	r, err := engine(t).Evaluate(q)
	if err != nil {
		t.Fatal(err)
	}
	return r
}

func TestBoardVerdicts(t *testing.T) {
	want := map[string]string{"field-sync": Ship, "outage-dispatch": Hold, "site-register": Hold, "site-assistant": Hold}
	for _, r := range engine(t).Board() {
		if r.Verdict != want[r.ID] {
			t.Errorf("%s: got %s want %s", r.ID, r.Verdict, want[r.ID])
		}
	}
}

func TestErrorBudget(t *testing.T) {
	b := ErrorBudget(Service{Target: 99.9, BadMin: 21.6, LastHour: 0.864})
	if b.Allowed != 43.2 || b.Remaining != 50 || b.BurnRate != 14.4 {
		t.Fatalf("%+v", b)
	}
}

func TestReliabilityFixGoesOutAsCanary(t *testing.T) {
	if r := eval(t, Request{Release: "outage-dispatch", Fixes: []string{"reliability"}}); r.Verdict != Canary {
		t.Fatal(r.Verdict)
	}
}

func TestSiteRegisterNeedsBothFixes(t *testing.T) {
	if r := eval(t, Request{Release: "site-register", Fixes: []string{"rebuild"}}); r.Verdict != Hold {
		t.Fatal(r.Verdict)
	}
	if r := eval(t, Request{Release: "site-register", Fixes: []string{"rebuild", "upgrade:geo-tile-parser"}}); r.Verdict != Ship {
		t.Fatal(r.Verdict, r.Findings)
	}
}

func TestChangedFileFailsProvenance(t *testing.T) {
	r := eval(t, Request{Release: "field-sync", Fixes: []string{"tamper"}})
	if r.Verdict != Hold || r.Areas[Supply] != Hold {
		t.Fatal(r.Verdict)
	}
}

func TestForgedSignature(t *testing.T) {
	a, _ := NewSigner()
	b, _ := NewSigner()
	r := Releases()[0]
	if got := Verify(a.Pub, b.Attest(r, TrustedBuilder), Artifact(r)); len(got) != 1 {
		t.Fatal(got)
	}
}

func TestAgentFixes(t *testing.T) {
	r := eval(t, Request{Release: "site-assistant"})
	if len(r.Findings) != 3 {
		t.Fatal(r.Findings)
	}
	r = eval(t, Request{Release: "site-assistant", Fixes: []string{"pin:permit-filing", "approve:file_permit", "shortlived"}})
	if r.Verdict != Ship {
		t.Fatal(r.Verdict, r.Findings)
	}
}

func TestException(t *testing.T) {
	x := Exception{Finding: "budget", Approver: "On-call lead", Reason: "Regulator deadline this week", Days: 7}
	r := eval(t, Request{Release: "outage-dispatch", Exceptions: []Exception{x}})
	if r.Verdict != Canary || !strings.Contains(r.Record, "until 2026-01-17") {
		t.Fatal(r.Verdict, r.Record)
	}
	for _, bad := range []Request{
		{Release: "outage-dispatch", Exceptions: []Exception{{Finding: "budget", Approver: "a", Reason: "short", Days: 7}}},
		{Release: "outage-dispatch", Exceptions: []Exception{{Finding: "budget", Approver: "a", Reason: "long enough reason", Days: 90}}},
		{Release: "site-register", Exceptions: []Exception{{Finding: "builder", Approver: "a", Reason: "long enough reason", Days: 1}}},
		{Release: "nope"},
	} {
		if _, err := engine(t).Evaluate(bad); err == nil {
			t.Errorf("accepted %+v", bad)
		}
	}
}
