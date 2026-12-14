package audit

import "testing"

func TestChainHoldsAndTamperIsCaught(t *testing.T) {
	l := New()
	for i := 0; i < 6; i++ {
		l.Append("token.mint", "alice", "graph-a@prod", "allowed")
	}
	es := l.Entries()
	if _, ok := Check(es); !ok {
		t.Fatal("clean chain must verify")
	}
	_, _, caught := TamperDemo(es)
	if !caught {
		t.Fatal("tampering must be caught")
	}
	es[2].Result = "denied"
	if b, ok := Check(es); ok || b != es[2].Seq {
		t.Fatalf("want break at %d, got %d ok=%v", es[2].Seq, b, ok)
	}
}

func TestEmptyLog(t *testing.T) {
	if _, ok := Check(nil); !ok {
		t.Fatal("empty log verifies")
	}
	if _, _, c := TamperDemo(nil); c {
		t.Fatal("nothing to tamper")
	}
}
