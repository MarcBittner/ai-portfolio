package gate

import (
	"testing"

	"rolloutgate/internal/burn"
)

func mk(tot, errs int) *burn.Series {
	s := &burn.Series{Total: make([]int, 20), Err: make([]int, 20)}
	for i := range s.Total {
		s.Total[i], s.Err[i] = tot, errs
	}
	return s
}

func TestDecisions(t *testing.T) {
	cases := []struct {
		name     string
		can, bas *burn.Series
		paging   bool
		want     string
	}{
		{"bad canary", mk(100, 40), mk(400, 0), true, "rollback"},
		{"matching canary", mk(100, 0), mk(400, 0), false, "promote"},
		{"too few requests", mk(10, 5), mk(400, 0), true, "hold"},
		{"no baseline left, paging", nil, nil, true, "revert"},
		{"no rollout, quiet", nil, nil, false, "none"},
	}
	for _, c := range cases {
		if got := Decide(c.can, c.bas, 19, 14, c.paging).Action; got != c.want {
			t.Errorf("%s: got %s want %s", c.name, got, c.want)
		}
	}
}
