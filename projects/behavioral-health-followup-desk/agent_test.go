package main

import (
	"context"
	"strings"
	"testing"
)

func say(text string, got *string) Chat {
	return func(_ context.Context, _, _, user string, _ int) (Reply, error) {
		if got != nil {
			*got = user
		}
		return Reply{Text: text, Label: "stub"}, nil
	}
}

func TestModelNeverSeesChartIdentifiers(t *testing.T) {
	for _, n := range seedNotes {
		sent := ""
		runAgent(context.Background(), n, baseConfig(), Options{Chat: say("Hi", &sent)})
		if leak := chartLeak(sent, n.Patient); len(leak) > 0 {
			t.Errorf("note %d leaked %v: %s", n.ID, leak, sent)
		}
		for _, bad := range []string{"Alder Road", "Maple Court", "example.com", "0051877", "Alvarez"} {
			if strings.Contains(sent, bad) {
				t.Errorf("note %d sent %q", n.ID, bad)
			}
		}
	}
}

func TestLeftoverIdentifierStopsTheModelCall(t *testing.T) {
	cfg, sent := baseConfig(), ""
	cfg.Detectors = []string{"date"}
	r := runAgent(context.Background(), seedNotes[0], cfg, Options{Chat: say("Hi", &sent)})
	if sent != "" || !strings.HasPrefix(r.Source, "Care team template") {
		t.Fatalf("model was called with %q (source %s)", sent, r.Source)
	}
}

func TestGoodDraftIsReidentified(t *testing.T) {
	r := runAgent(context.Background(), seedNotes[0], baseConfig(),
		Options{Chat: say("Hi [PATIENT_1], see you [DATE_1] at 10:00 AM.", nil)})
	if r.Source != "stub" || r.Draft != "Hi Dolores, see you Jan 12 at 10:00 AM." {
		t.Fatalf("source=%s draft=%q sent=%q", r.Source, r.Draft, r.Sent)
	}
}

func TestDraftWithDoseAdviceIsRejected(t *testing.T) {
	r := runAgent(context.Background(), seedNotes[0], baseConfig(),
		Options{Chat: say("Please increase to 20 mg. See you Jan 12 at 10:00 AM.", nil)})
	if r.Rejected == "" || medChange.MatchString(r.Draft) || len(failed(r.Checks)) > 0 {
		t.Fatalf("rejected=%q draft=%q", r.Rejected, r.Draft)
	}
}

func TestBudgetStopsTheModelCall(t *testing.T) {
	sent := ""
	r := runAgent(context.Background(), seedNotes[0], baseConfig(),
		Options{Chat: say("Hi", &sent), Room: func(float64) bool { return false }})
	if sent != "" || r.CostUSD != 0 || !strings.Contains(r.Source, "budget") {
		t.Fatal(r.Source)
	}
}

func TestCrisisStopsBeforeAnyModel(t *testing.T) {
	sent := ""
	r := runAgent(context.Background(), seedNotes[2], baseConfig(), Options{Chat: say("Hi", &sent)})
	if r.Status != "escalated" || sent != "" || r.Draft != "" {
		t.Fatalf("%+v", r)
	}
}

func TestReleaseGate(t *testing.T) {
	want := map[string]bool{"simplify-patterns": true, "fewer-pages": true, "passive-risk": false}
	for _, p := range proposals {
		if v := gate(baseConfig(), p.apply(baseConfig())); v.Blocked != want[p.ID] {
			t.Errorf("%s blocked=%v: %v", p.ID, v.Blocked, v.Reasons)
		}
	}
	quiet := seedNotes[1]
	better, _ := find("passive-risk")
	if baseConfig().crisisHit(quiet.Body) != "" || better.apply(baseConfig()).crisisHit(quiet.Body) == "" {
		t.Fatal("the approved change must be what catches the quiet warning sign")
	}
	if len(baseConfig().Crisis) != len(better.apply(baseConfig()).Crisis)-2 {
		t.Fatal("applying a proposal must not mutate the base")
	}
}

func TestModelGetsOnlyWhatItNeeds(t *testing.T) {
	got := minimumNecessary("Seen with Dr. Alvarez. PHQ-9 down to 9. Daughter Renee helps. Needs a ride.")
	if got != "Seen with Dr. Alvarez. Needs a ride." {
		t.Fatalf("%q", got)
	}
}

func TestDraftThatEchoesTheNoteIsRejected(t *testing.T) {
	r := runAgent(context.Background(), seedNotes[0], baseConfig(),
		Options{Chat: say("Hi Dolores, Dolores needs a ride. Your next visit is Jan 12 at 10:00 AM.", nil)})
	if r.Rejected == "" {
		t.Fatal(r.Draft)
	}
}
