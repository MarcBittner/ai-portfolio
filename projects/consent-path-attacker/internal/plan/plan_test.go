package plan

import (
	"os"
	"strings"
	"testing"

	"consentpath/internal/openapi"
	"consentpath/internal/rules"
)

func example(t *testing.T) *openapi.Doc {
	t.Helper()
	raw, err := os.ReadFile("../../examples/gatekeep/api.yaml")
	if err != nil {
		t.Fatal(err)
	}
	d, err := openapi.Parse(raw)
	if err != nil {
		t.Fatal(err)
	}
	return d
}

func TestEachMatchSaysHowSureItIs(t *testing.T) {
	d := example(t)
	if len(d.Ops) != 14 {
		t.Errorf("%d calls", len(d.Ops))
	}
	have := map[Edge]bool{}
	g := Build(d)
	for _, e := range g.Edges {
		have[e] = true
	}
	for _, want := range []Edge{
		{"startSession", "body:session_id", "requestFeature", "path:session_id", BySchema},
		{"readSession", "header:ETag", "readSession", "header:If-None-Match", BySchema},
		{"startSession", "body:consent_id", "requestFeature", "body:consent_id", ByName},
		{"createConsent", "body:consent_id", "decideConsent", "path:id", ByGuess},
	} {
		if !have[want] {
			t.Errorf("missing %+v", want)
		}
	}
	for e := range have {
		if strings.HasSuffix(e.Input, ":id") && strings.HasSuffix(e.Output, "session_id") {
			t.Errorf("a consent was matched to a session: %+v", e)
		}
	}
	if len(g.Open) != 0 {
		t.Errorf("open: %v", g.Open)
	}
}

func TestTheStarterRulesFileCanBeReadBack(t *testing.T) {
	d := example(t)
	text := StarterRules(d, Build(d))
	f, err := rules.Parse([]byte(text), d)
	if err != nil {
		t.Fatalf("%v\n%s", err, text)
	}
	if f.Judge.Subject != "session_id" || f.Judge.StartedBy != "startSession" || f.Judge.Read != "readSession" || f.Judge.EventsCall != "listEvents" {
		t.Errorf("%+v", f.Judge)
	}
}
