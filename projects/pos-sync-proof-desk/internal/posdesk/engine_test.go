package posdesk

import (
	"testing"
	"time"
)

func settle(t *testing.T, e *Engine) {
	t.Helper()
	deadline := time.Now().Add(5 * time.Second)
	for time.Now().Before(deadline) {
		if e.State().Pending == 0 {
			return
		}
		time.Sleep(10 * time.Millisecond)
	}
	t.Fatal("queue did not drain")
}

func TestDollarPagesDeadLetterUntilFit(t *testing.T) {
	e := New(2)
	e.Sync("Brass Rail Group", false)
	settle(t, e)
	if e.State().Dead != 1 {
		t.Fatalf("want 1 dead-letter page, got %d", e.State().Dead)
	}
	n, _ := e.Fit("tabline")
	if n != 1 {
		t.Fatalf("redrove %d", n)
	}
	settle(t, e)
	if e.State().Dead != 0 {
		t.Fatal("dead-letter not cleared by fit")
	}
}

func TestStaleTotalHeldAndReplayIdempotent(t *testing.T) {
	e := New(2)
	e.Sync("Brass Rail Group", false)
	settle(t, e)
	before := e.State().Stored
	e.Sync("Brass Rail Group", true)
	settle(t, e)
	if after := e.State().Stored; after != before {
		t.Fatalf("replay changed store %d -> %d", before, after)
	}
	held := 0
	for _, i := range e.State().Issues {
		if i.Rule == "total-mismatch" {
			held++
		}
	}
	if held != 1 {
		t.Fatalf("want 1 held page, got %d", held)
	}
}

func TestBadRowsNeverStored(t *testing.T) {
	e := New(2)
	for _, g := range Groups {
		e.Sync(g.Name, false)
	}
	settle(t, e)
	for _, p := range e.State().Proofs {
		if p.Violation != 0 {
			t.Fatalf("%s: %d violating rows stored", p.Provider, p.Violation)
		}
	}
}

func TestNewSourceNeedsNoPipelineChange(t *testing.T) {
	e := New(2)
	e.Sync("Harbor Taverns", false)
	settle(t, e)
	if len(e.State().Registry) != 2 {
		t.Fatal("invoices must not exist before it is added")
	}
	e.AddSource()
	e.Sync("Harbor Taverns", false)
	settle(t, e)
	var inv *Proof
	st := e.State()
	for i := range st.Proofs {
		if st.Proofs[i].Provider == "invoices" {
			inv = &st.Proofs[i]
		}
	}
	if inv == nil || inv.Rows == 0 {
		t.Fatal("invoice rows not stored")
	}
}
