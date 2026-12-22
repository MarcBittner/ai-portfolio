package plancheck

import (
	"os"
	"testing"
)

func TestExamplePlan(t *testing.T) {
	b, err := os.ReadFile("../../examples/plan.json")
	if err != nil {
		t.Fatal(err)
	}
	r, err := Check(b)
	if err != nil {
		t.Fatal(err)
	}
	var got []string
	for _, v := range r.Violations {
		got = append(got, v.Rule)
	}
	if r.Checked != 3 || len(got) != 3 || got[0] != "storage-redundancy" || got[1] != "vault-purge" || got[2] != "tag-tier" {
		t.Fatalf("checked %d, violations %v", r.Checked, got)
	}
}

func TestRejectsNonPlans(t *testing.T) {
	for _, in := range []string{"nope", "{}"} {
		if _, err := Check([]byte(in)); err == nil {
			t.Errorf("%q accepted", in)
		}
	}
}
