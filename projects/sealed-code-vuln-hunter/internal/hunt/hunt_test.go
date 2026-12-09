package hunt

import (
	"context"
	"testing"

	"hunter/internal/target"
)

type fake struct{ p Proposal }

func (f fake) Propose(context.Context, string, string, string) (Reply, error) {
	return Reply{Proposal: f.p, Tier: "fallback"}, nil
}

func unit(id string) target.Unit {
	for _, u := range target.Units {
		if u.ID == id {
			return u
		}
	}
	panic(id)
}

func TestEvalGate(t *testing.T) {
	s := Eval()
	if !s.Pass || s.ProvedPrecision != 1 || s.Recall != 1 || s.MatcherPrecision >= 1 {
		t.Fatalf("\n%s", s)
	}
}

func TestModelClaimAloneIsNotAFinding(t *testing.T) {
	u := unit("avatar")
	f := Analyse(context.Background(), fake{Proposal{true, "../../etc/secrets/db"}}, u, string(target.Source(u.File)), "", &Usage{})
	if f.Verdict != "dismissed" {
		t.Fatal(f.Verdict)
	}
}

func TestModelPayloadIsCreditedOnlyWhenItWorks(t *testing.T) {
	u := unit("webhook")
	src := string(target.Source(u.File))
	good := Analyse(context.Background(), fake{Proposal{true, "http://metadata.internal/"}}, u, src, "", &Usage{})
	bad := Analyse(context.Background(), fake{Proposal{true, "http://localhost/"}}, u, src, "", &Usage{})
	if good.ProvedBy != "model" || bad.ProvedBy != "rules" || bad.Verdict != "confirmed" {
		t.Fatal(good.ProvedBy, bad.ProvedBy, bad.Verdict)
	}
}

func TestParseProposal(t *testing.T) {
	if p, err := ParseProposal("sure:\n```json\n{\"vulnerable\":true,\"input\":\"http://x\"}\n```"); err != nil || p.Input != "http://x" {
		t.Fatal(p, err)
	}
	for _, bad := range []string{"no", `{"vulnerable":true}`, "{"} {
		if _, err := ParseProposal(bad); err == nil {
			t.Fatal("accepted", bad)
		}
	}
}
