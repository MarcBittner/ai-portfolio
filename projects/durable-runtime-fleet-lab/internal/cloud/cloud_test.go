package cloud

import (
	"errors"
	"testing"
)

func TestIdempotentKeyCreatesOnce(t *testing.T) {
	c := New()
	op := Op{Name: "lb", Resource: true, Monthly: 18}
	a, r1, _ := c.Do(op, "t1", "wf-1", "wf-1/3")
	b, r2, _ := c.Do(op, "t1", "wf-1", "wf-1/3")
	if a != b || r1 || !r2 {
		t.Fatalf("a=%s b=%s replayed=%v,%v", a, b, r1, r2)
	}
	if len(c.Resources()) != 1 {
		t.Fatalf("want 1 resource, got %d", len(c.Resources()))
	}
	if calls, dd := c.Counters(); calls != 2 || dd != 1 {
		t.Fatalf("calls=%d deduped=%d", calls, dd)
	}
}

func TestNoKeyDuplicates(t *testing.T) {
	c := New()
	op := Op{Name: "vpce", Resource: true, Monthly: 7.3}
	c.Do(op, "t1", "wf-1", "")
	c.Do(op, "t1", "wf-1", "")
	if len(c.Resources()) != 2 {
		t.Fatalf("want 2 resources, got %d", len(c.Resources()))
	}
}

func TestUniqueOpRejectsSecondCreate(t *testing.T) {
	c := New()
	op := Op{Name: "ns", Resource: true, Unique: true}
	if _, _, err := c.Do(op, "t1", "wf-1", ""); err != nil {
		t.Fatal(err)
	}
	if _, _, err := c.Do(op, "t1", "wf-1", ""); !errors.Is(err, ErrAlreadyExists) {
		t.Fatalf("err=%v", err)
	}
	if _, _, err := c.Do(op, "t2", "wf-2", ""); err != nil {
		t.Fatalf("other tenant: %v", err)
	}
}
