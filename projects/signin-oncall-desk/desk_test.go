package main

import (
	"net/http"
	"net/http/httptest"
	"strings"
	"testing"
)

func view(t *testing.T, steps ...Step) View {
	t.Helper()
	v, err := Build(steps)
	if err != nil {
		t.Fatal(err)
	}
	return v
}

func find(v View, id string) Card {
	for _, c := range v.Cards {
		if c.ID == id {
			return c
		}
	}
	return Card{}
}

func TestOpeningPages(t *testing.T) {
	want := map[string][]string{"eu-token": {"FastBurn"}, "us-mfa": {"FastBurn"}, "ap-authorize": {"SlowBurn"}, "us-userinfo": nil}
	for id, names := range want {
		var got []string
		for _, r := range firedAtOpen(incident(id)) {
			got = append(got, r.Name)
		}
		if strings.Join(got, ",") != strings.Join(names, ",") {
			t.Errorf("%s fired %v, want %v", id, got, names)
		}
	}
}

func TestShortSpikeDoesNotPage(t *testing.T) {
	c := find(view(t), "us-userinfo")
	if c.Status != "watching" || c.Windows[0].Short <= c.Windows[0].Threshold {
		t.Fatalf("expected a hot 5 minute window without a page, got %+v", c.Windows[0])
	}
}

func TestOnlyTheRightActionRecovers(t *testing.T) {
	for _, in := range Incidents {
		if in.Fix == "" {
			continue
		}
		for _, a := range Actions {
			got := find(view(t, Step{Incident: in.ID, Action: a.ID}, Step{Wait: 40}), in.ID).CanResolve
			if got != (a.ID == in.Fix) {
				t.Errorf("%s with %s: recovered=%v", in.ID, a.ID, got)
			}
		}
	}
}

func TestResolveIsRefusedUntilRecovered(t *testing.T) {
	early := []Step{{Incident: "eu-token", Action: "rollback"}, {Resolve: "eu-token"}}
	if _, err := Build(early); err == nil {
		t.Fatal("resolved while still over the threshold")
	}
	v := view(t, Step{Incident: "eu-token", Action: "rollback"}, Step{Wait: 10}, Step{Resolve: "eu-token"})
	c := find(v, "eu-token")
	if c.Status != "resolved" || !strings.Contains(c.Postmortem, "02:50 resolved") {
		t.Fatalf("status %s, review %q", c.Status, c.Postmortem)
	}
	if c.Windows[0].Long <= c.Windows[0].Threshold {
		t.Fatal("the 1 hour window should still remember the outage")
	}
	if !strings.Contains(v.Handoff, "EU /oauth/token: resolved 02:50") || !strings.Contains(v.Handoff, "US /mfa/challenge: STILL PAGING") {
		t.Fatal(v.Handoff)
	}
}

func TestLaterActionDoesNotUndoTheFix(t *testing.T) {
	v := view(t, Step{Incident: "eu-token", Action: "rollback"}, Step{Incident: "eu-token", Action: "scale"}, Step{Wait: 10})
	if !find(v, "eu-token").CanResolve {
		t.Fatal("fix was lost")
	}
}

func TestBadSteps(t *testing.T) {
	for _, s := range []Step{{Wait: -5}, {Wait: 600}, {Incident: "nope", Action: "scale"}, {Incident: "eu-token", Action: "nope"}, {Resolve: "us-userinfo"}} {
		if _, err := Build([]Step{s}); err == nil {
			t.Errorf("accepted %+v", s)
		}
	}
}

func TestTerraformMatchesRules(t *testing.T) {
	tf := Terraform()
	for _, want := range []string{"SigninFastBurn", "[1h]", "[5m]", "0.0144", "SigninSlowBurn", "[6h]", "[30m]", "0.0060"} {
		if !strings.Contains(tf, want) {
			t.Errorf("missing %s", want)
		}
	}
}

func TestHTTP(t *testing.T) {
	mux := NewMux()
	for _, c := range []struct {
		method, path, body string
		code               int
	}{
		{"GET", "/", "", 200},
		{"GET", "/health", "", 200},
		{"GET", "/api/alerts.tf", "", 200},
		{"POST", "/api/shift", `{"steps":[]}`, 200},
		{"POST", "/api/shift", `{"steps":[{"resolve":"us-mfa"}]}`, http.StatusConflict},
		{"POST", "/api/shift", `nope`, 400},
	} {
		w := httptest.NewRecorder()
		mux.ServeHTTP(w, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		if w.Code != c.code {
			t.Errorf("%s %s %s: %d", c.method, c.path, c.body, w.Code)
		}
	}
}
