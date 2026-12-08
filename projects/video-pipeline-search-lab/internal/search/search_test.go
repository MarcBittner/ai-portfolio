package search

import (
	"testing"

	"vidlab/internal/corpus"
)

func TestTenantIsolation(t *testing.T) {
	ix := Build("clinic")
	for _, m := range Modes {
		for _, h := range ix.Search("forklift tires pallets freezer", m, 10) {
			if corpus.Videos[0].ID == h.Video || h.Video < "v06" {
				t.Fatalf("%s returned %s from another tenant", m, h.ID)
			}
		}
	}
}

func TestEvalGate(t *testing.T) {
	if err := Gate(Eval()); err != nil {
		t.Fatal(err)
	}
}

func TestTokensDropStopwords(t *testing.T) {
	got := Tokens("How do I check the Forklift tires?")
	if len(got) != 3 || got[0] != "check" || got[2] != "tires" {
		t.Fatalf("%v", got)
	}
}

func TestEveryGoldIDExists(t *testing.T) {
	idx := map[string]*Index{"warehouse": Build("warehouse"), "clinic": Build("clinic")}
	for _, q := range corpus.Queries {
		if _, ok := idx[q.Tenant].byID[q.Gold]; !ok {
			t.Fatalf("gold %s missing for tenant %s", q.Gold, q.Tenant)
		}
	}
}

func TestDeterministic(t *testing.T) {
	a, b := Eval(), Eval()
	for i := range a {
		if a[i] != b[i] {
			t.Fatal("eval not deterministic")
		}
	}
}
