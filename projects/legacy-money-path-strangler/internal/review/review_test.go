package review

import (
	"reflect"
	"sort"
	"testing"
)

func ids(r Result) []string {
	set := map[string]bool{}
	for _, f := range r.Findings {
		set[f.ID] = true
	}
	out := []string{}
	for k := range set {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

func TestSamples(t *testing.T) {
	for _, s := range Samples() {
		r, err := Check(s.Code)
		if err != nil {
			t.Fatalf("%s: %v", s.ID, err)
		}
		if !reflect.DeepEqual(ids(r), s.Expect) || r.Verdict != s.Want {
			t.Errorf("%s: %v %s want %v %s", s.ID, ids(r), r.Verdict, s.Expect, s.Want)
		}
	}
}

func TestNearMissesNotFlagged(t *testing.T) {
	r, _ := Check("var latencyMs, ratio float64\nfunc f(x int64) int64 { return x * 2 }")
	if len(r.Findings) != 0 {
		t.Errorf("%+v", r.Findings)
	}
}

func TestParseFloatAndExprStmt(t *testing.T) {
	r, _ := Check("func f(c *P, s string, idem string) {\n\tv, _ := strconv.ParseFloat(s, 64)\n\tc.Charge(idem, v)\n}")
	got := ids(r)
	if !reflect.DeepEqual(got, []string{"MP-1", "MP-3"}) {
		t.Errorf("%v", got)
	}
}

func TestBadSource(t *testing.T) {
	if _, err := Check("func ((("); err == nil {
		t.Error("parsed garbage")
	}
}
