package guard

import (
	"errors"
	"testing"
)

func TestGuard(t *testing.T) {
	g := New([]string{"a"}, []string{"read"}, 2)
	if err := g.Check("read", "a"); err != nil {
		t.Fatal(err)
	}
	if err := g.Check("read", "b"); !errors.Is(err, ErrScope) {
		t.Fatalf("out of scope: %v", err)
	}
	if err := g.Check("revoke_access", ""); !errors.Is(err, ErrWrite) {
		t.Fatalf("write: %v", err)
	}
	if err := g.Check("mystery", ""); !errors.Is(err, ErrUnknown) {
		t.Fatalf("unknown: %v", err)
	}
	if g.Used() != 1 {
		t.Fatalf("refused calls must not spend budget, used %d", g.Used())
	}
	_ = g.Check("read", "a")
	if err := g.Check("read", "a"); !errors.Is(err, ErrBudget) {
		t.Fatalf("budget: %v", err)
	}
	g2 := New(nil, []string{"read"}, 5)
	g2.Kill()
	if err := g2.Check("read", ""); !errors.Is(err, ErrKilled) {
		t.Fatalf("kill: %v", err)
	}
}
