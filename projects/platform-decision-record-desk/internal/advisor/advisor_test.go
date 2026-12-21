package advisor

import (
	"strings"
	"testing"
)

var even = map[string]int{"phi": 3, "fit": 3, "speed": 3, "ops": 3, "test": 3, "undo": 3}

func TestRankingAndMargin(t *testing.T) {
	sc, _ := FindScenario("prior-auth-rules")
	a := Analyse(sc, even)
	if a.Ranking[0].Option.ID != "extend-monolith" || a.Ranking[0].Rank != 1 {
		t.Fatalf("top = %s", a.Ranking[0].Option.ID)
	}
	if a.Margin <= 0 {
		t.Fatalf("margin %v", a.Margin)
	}
}

func TestSensitivityFlip(t *testing.T) {
	sc, _ := FindScenario("prior-auth-rules")
	w := map[string]int{"phi": 1, "fit": 1, "speed": 1, "ops": 1, "test": 3, "undo": 2}
	a := Analyse(sc, w)
	if a.Ranking[0].Option.ID != "sync-service" {
		t.Fatalf("base winner %s", a.Ranking[0].Option.ID)
	}
	found := false
	for _, f := range a.Flips {
		if f.Criterion == "test" && f.Weight == 0 && f.Winner == "extend-monolith" {
			found = true
		}
	}
	if !found {
		t.Fatal("expected a weight that changes the winner")
	}
	w = map[string]int{"phi": 0, "fit": 0, "speed": 0, "ops": 0, "test": 5, "undo": 5}
	if Analyse(sc, w).Ranking[0].Option.ID == "extend-monolith" {
		t.Fatal("testability and reversibility weights should demote the monolith")
	}
}

func TestVendorEngineBlockedByStandards(t *testing.T) {
	sc, _ := FindScenario("prior-auth-rules")
	for _, r := range Analyse(sc, even).Ranking {
		if r.Option.ID == "vendor-engine" && !r.Blocked {
			t.Fatal("API-key auth and no audit log must block")
		}
	}
}

func TestWeightValidation(t *testing.T) {
	if ValidateWeights(map[string]int{"phi": 9}) == nil {
		t.Fatal("expected error")
	}
	z := map[string]int{"phi": 0, "fit": 0, "speed": 0, "ops": 0, "test": 0, "undo": 0}
	if ValidateWeights(z) == nil {
		t.Fatal("all zero must fail")
	}
}

func TestProposeRules(t *testing.T) {
	s := NewStore()
	if _, err := s.Propose(Proposal{Scenario: "prior-auth-rules", Author: "ana", Weights: even, Chosen: "event-service"}); err == nil {
		t.Fatal("non-top choice without override must fail")
	}
	if _, err := s.Propose(Proposal{Scenario: "prior-auth-rules", Author: "ana", Weights: even, Chosen: "event-service", Override: "replay on policy change"}); err == nil {
		t.Fatal("warn drift without exception must fail")
	}
	d, err := s.Propose(Proposal{Scenario: "prior-auth-rules", Author: "ana", Weights: even, Chosen: "extend-monolith"})
	if err != nil || d.Status != "proposed" {
		t.Fatalf("%v %v", d, err)
	}
}

func TestReviewWorkflow(t *testing.T) {
	s := NewStore()
	d, _ := s.Propose(Proposal{Scenario: "prior-auth-rules", Author: "ana", Weights: even, Chosen: "extend-monolith"})
	if _, err := s.Review(d.ID, Review{Reviewer: "Ana", Role: "architect", Verdict: "approve"}); err == nil {
		t.Fatal("author must not review own decision")
	}
	d, _ = s.Review(d.ID, Review{Reviewer: "bo", Role: "engineer", Verdict: "approve"})
	d, _ = s.Review(d.ID, Review{Reviewer: "cy", Role: "engineer", Verdict: "approve"})
	if d.Status != "proposed" || !strings.Contains(strings.Join(d.Reasons, ";"), "architect") {
		t.Fatalf("%s %v", d.Status, d.Reasons)
	}
	d, _ = s.Review(d.ID, Review{Reviewer: "di", Role: "architect", Verdict: "changes", Comment: "add rollback test"})
	if d.Status != "changes-requested" {
		t.Fatal(d.Status)
	}
	d, _ = s.Review(d.ID, Review{Reviewer: "di", Role: "architect", Verdict: "approve"})
	if d.Status != "accepted" {
		t.Fatalf("%s %v", d.Status, d.Reasons)
	}
}

func TestBlockedChoiceRejected(t *testing.T) {
	s := NewStore()
	d, err := s.Propose(Proposal{Scenario: "prior-auth-rules", Author: "ana", Weights: map[string]int{"phi": 0, "fit": 0, "speed": 0, "ops": 5, "test": 0, "undo": 0}, Chosen: "vendor-engine",
		Exceptions: map[string]string{"language": "x", "api": "x", "messaging": "x", "deploy": "x", "contractTests": "x"}})
	if err != nil || d.Status != "rejected" {
		t.Fatalf("%v %v", d, err)
	}
}

func TestADRMarkdown(t *testing.T) {
	s := NewStore()
	d, _ := s.Propose(Proposal{Scenario: "prior-auth-rules", Author: "ana", Weights: even, Chosen: "extend-monolith"})
	md := d.Markdown()
	for _, want := range []string{"# ADR-001", "## Options considered", "## Verification", "## Rollout", "audit-log"} {
		if !strings.Contains(md, want) {
			t.Fatalf("missing %q in\n%s", want, md)
		}
	}
}
