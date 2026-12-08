package detect

import (
	"testing"

	"triage/internal/dataset"
)

func TestOpsAndTest(t *testing.T) {
	ev := []dataset.Event{
		{ID: "a", Action: "Put", Attrs: map[string]string{"n": "50", "k": "x"}},
		{ID: "b", Action: "Put", Attrs: map[string]string{"n": "5", "k": "x"}},
		{ID: "c", Action: "Get", Attrs: map[string]string{"n": "99"}},
	}
	r := Rule{Conds: []Cond{{"action", "eq", "Put"}, {"attrs.n", "gt", "10"}, {"attrs.k", "in", "x,y"}}}
	got := r.Test(ev, []string{"a"})
	if !got.Pass || len(got.Hits) != 1 || got.Hits[0] != "a" {
		t.Fatalf("%+v", got)
	}
	loose := Rule{Conds: []Cond{{"action", "eq", "Put"}}}
	if res := loose.Test(ev, []string{"a"}); res.Pass || len(res.FalseHits) != 1 {
		t.Fatalf("a rule that also fires on b must fail: %+v", res)
	}
	if (Rule{}).Matches(ev[0]) {
		t.Fatal("empty rule must never match")
	}
	if !(Cond{"attrs.k", "not_in", "p,q"}).match(ev[0]) || (Cond{"attrs.k", "not_contains", "x"}).match(ev[0]) {
		t.Fatal("negated ops")
	}
}
