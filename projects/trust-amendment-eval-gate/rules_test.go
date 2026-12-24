package main

import (
	"context"
	"testing"
)

func report(t *testing.T, pipe, base string, cases []Case) Report {
	t.Helper()
	ctx := context.Background()
	b := extract(ctx, base, nil)
	return score(cases, b.Answers, extract(ctx, pipe, nil).Answers)
}

func got(pipe, trust, field string) Answer {
	return extract(context.Background(), pipe, nil).Answers[trust+"/"+field]
}

func TestAmendmentStack(t *testing.T) {
	for _, c := range []struct{ trust, field, want string }{
		{"hollis", "age", "30"},              // revocation revives the earlier amendment
		{"quillen", "age", "30"},             // unsigned draft ignored
		{"marrow", "protector", none},        // restatement wipes
		{"adeyemi", "age", "28"},             // substitution
		{"vance", "gift", "$25,000"},         // substitution takes the new amount
		{"quillen", "trustee", "Helen Sato"}, // replacement
	} {
		if a := got(applyOps, c.trust, c.field); a.Value != c.want {
			t.Errorf("%s %s = %q, want %q", c.trust, c.field, a.Value, c.want)
		}
	}
	if a := got(latestMention, "hollis", "age"); a.Value != "35" {
		t.Errorf("production should still show its bug, got %q", a.Value)
	}
}

func TestBetterOverallButOneRegressionIsBlocked(t *testing.T) {
	r := report(t, applyOps, latestMention, seedCases)
	if r.BaseRight != 7 || r.Right != 10 || len(r.Regressions) != 1 || r.Regressions[0] != "vance/trustee" || r.Pass {
		t.Fatalf("%+v", r)
	}
}

func TestUnreadAmendmentGoesToAPerson(t *testing.T) {
	a := got(reviewGuard, "vance", "trustee")
	if !a.Review || a.Para != "vance-1.a" {
		t.Fatalf("%+v", a)
	}
	if a := got(reviewGuard, "adeyemi", "trustee"); !a.Review || a.Value == "Celia Brandt" {
		t.Fatalf("%+v", a)
	}
	r := report(t, reviewGuard, latestMention, seedCases)
	if r.Right != 10 || r.Review != 1 || len(r.Regressions) != 0 || !r.Pass {
		t.Fatalf("%+v", r)
	}
}

func TestSilentlyWrongWhereProductionAskedIsARegression(t *testing.T) {
	r := report(t, applyOps, reviewGuard, seedCases)
	if r.Pass || len(r.Regressions) != 1 {
		t.Fatalf("%+v", r)
	}
}

func TestCorrectionMustStandOnALiveParagraph(t *testing.T) {
	for _, c := range []struct {
		trust, field, value, para string
		status                    int
	}{
		{"adeyemi", "trustee", "Celia Brandt", "adeyemi-2.a", 409}, // unsigned
		{"hollis", "age", "35", "hollis-2.a", 409},                 // revoked
		{"marrow", "protector", "Owen Castell", "marrow-0.b", 409}, // restated away
		{"adeyemi", "trustee", "Celia Brandt", "adeyemi-1.b", 422}, // not in the paragraph
		{"adeyemi", "trustee", "Jonah", "adeyemi-1.b", 422},        // half a name
		{"adeyemi", "trustee", "Jonah Abara", "vance-1.a", 422},    // another household
		{"adeyemi", "trustee", "Jonah Abara", "adeyemi-1.b", 0},
		{"adeyemi", "age", "28", "adeyemi-1.a", 0},
		{"adeyemi", "age", "21", "adeyemi-1.a", 422}, // the replaced number
	} {
		_, err := checkCorrection(c.trust, c.field, c.value, c.para)
		if status(err) != c.status {
			t.Errorf("%+v: %v", c, err)
		}
	}
}

// A substitution of some other word in the section is not a new value.
func TestSubstitutionOfAnotherWordIsNotRead(t *testing.T) {
	for _, section := range []string{"3.1", "7.1", "9.1", "4.2"} {
		para := Para{ID: "x", Section: section, Text: `Section ` + section + ` is amended by substituting "act" for "serve".`}
		if op, ok := readAmendment(trusts[0], para); ok {
			t.Errorf("§%s read as %q", section, op.Value)
		}
	}
}

func TestUnreadRestatedSectionGoesToAPerson(t *testing.T) {
	tr := Trust{ID: "x", Fields: []Field{gift}, Docs: []Doc{
		doc("x-0", "Trust Agreement", "2001-01-01", true, p("3.1", "Section 3.1. The Trustee shall distribute $5,000 to a school.")),
		doc("x-1", "Amended and Restated Trust Agreement", "2002-01-01", true,
			p("", "This trust agreement is amended and restated in its entirety."),
			p("3.1", "Section 3.1. The Trustee may make gifts as it sees fit.")),
	}}
	if a := apply(tr, ruleOps(tr), true)["gift"]; !a.Review || a.Para != "x-1.b" {
		t.Fatalf("%+v", a)
	}
}
