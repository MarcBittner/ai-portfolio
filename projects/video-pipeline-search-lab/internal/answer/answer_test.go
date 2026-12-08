package answer

import (
	"context"
	"errors"
	"testing"

	"vidlab/internal/llm"
	"vidlab/internal/search"
)

type fake struct {
	text string
	err  error
}

func (f fake) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return llm.Reply{Text: f.text, Tier: "fallback", Label: "small CPU model"}, f.err
}

func TestAcceptsCitationFromRetrievedSet(t *testing.T) {
	ix := search.Build("warehouse")
	r := Ask(context.Background(), fake{text: "Check the tires, forks and chains. [v01.1.1]"}, ix, "how do I check the forklift tires", "v")
	if r.Source != "fallback" || len(r.Citations) != 1 || r.Citations[0] != "v01.1.1" {
		t.Fatalf("%+v", r)
	}
}

func TestRejectsUnretrievedCitation(t *testing.T) {
	ix := search.Build("warehouse")
	r := Ask(context.Background(), fake{text: "Sure. [v06.1.1]"}, ix, "how do I check the forklift tires", "v")
	if r.Source != "rules" || r.Label != "extractive fallback" || r.Note == "" {
		t.Fatalf("%+v", r)
	}
}

func TestRejectsUncitedAnswer(t *testing.T) {
	ix := search.Build("warehouse")
	r := Ask(context.Background(), fake{text: "Check the tires."}, ix, "how do I check the forklift tires", "v")
	if r.Source != "rules" {
		t.Fatalf("%+v", r)
	}
}

func TestBusyAndNoGatewayFallBack(t *testing.T) {
	ix := search.Build("warehouse")
	if r := Ask(context.Background(), fake{err: llm.ErrBusy}, ix, "propane truck inspection", "v"); r.Source != "rules" {
		t.Fatalf("%+v", r)
	}
	if r := Ask(context.Background(), nil, ix, "propane truck inspection", "v"); r.Source != "rules" || r.Citations[0] == "" {
		t.Fatalf("%+v", r)
	}
	if r := Ask(context.Background(), fake{err: errors.New("x")}, ix, "propane truck inspection", "v"); r.Source != "rules" {
		t.Fatalf("%+v", r)
	}
}

func TestAbstainsOutsideTenantWithoutCallingModel(t *testing.T) {
	clinic := search.Build("clinic")
	called := false
	r := Ask(context.Background(), spy{&called}, clinic, "how do I check the forklift tires", "v")
	if !r.Abstained || called || len(r.Hits) > 0 && r.Hits[0].Video < "v06" {
		t.Fatalf("%+v called=%v", r, called)
	}
}

type spy struct{ called *bool }

func (s spy) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	*s.called = true
	return llm.Reply{}, nil
}

func TestAbstentionRates(t *testing.T) {
	s := Abstention()
	if s.FalseAbstain > 3 || s.CorrectAbstain < 6 {
		t.Fatalf("%+v", s)
	}
}

func TestGuidedSamplesBehaveAsDocumented(t *testing.T) {
	w, c := search.Build("warehouse"), search.Build("clinic")
	for _, tc := range []struct {
		ix      *search.Index
		q       string
		abstain bool
	}{
		{w, "how do I check the forklift tires", false},
		{w, "what makes a pallet jack fall through", false},
		{c, "cannot afford the whole bill", false},
		{c, "can I chew gum before surgery", false},
		{c, "how do I check the forklift tires", true},
	} {
		if got := weak(tc.ix, tc.q); got != tc.abstain {
			t.Fatalf("%q abstain=%v want %v", tc.q, got, tc.abstain)
		}
	}
}

func TestRejectsCitedSegmentThatDoesNotSupportTheAnswer(t *testing.T) {
	ix := search.Build("clinic")
	r := Ask(context.Background(), fake{text: "Chewing gum before surgery is acceptable. [v06.1.1]"}, ix, "can I chew gum before surgery", "v")
	if r.Label != "extractive fallback" || r.Citations[0] != "v06.1.2" {
		t.Fatalf("%+v", r)
	}
}
