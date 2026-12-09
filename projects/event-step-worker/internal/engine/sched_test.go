package engine

import "testing"

func TestPick(t *testing.T) {
	q := []string{"a1", "a2", "b1"}
	tenant := func(id string) string { return id[:1] }
	for _, c := range []struct {
		running map[string]int
		fair    bool
		want    int
	}{
		{map[string]int{"a": 2}, false, 0},
		{map[string]int{"a": 1}, true, 2},
		{map[string]int{}, true, 0},
		{map[string]int{"a": 2, "b": 2}, true, -1},
	} {
		if got := Pick(q, tenant, c.running, 2, c.fair); got != c.want {
			t.Errorf("running=%v fair=%v: got %d want %d", c.running, c.fair, got, c.want)
		}
	}
}
