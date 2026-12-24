package evidence

import "testing"

func TestChain(t *testing.T) {
	var c []Event
	c = Append(c, Event{Type: "started", Actor: "dana"})
	c = Append(c, Event{Type: "approved", Actor: "lee"})
	c = Append(c, Event{Type: "completed"})
	if Verify(c) != 0 {
		t.Fatal("intact chain rejected")
	}
	c[1].Actor = "dana"
	if got := Verify(c); got != 2 {
		t.Fatalf("edit found at %d", got)
	}
	cut := append([]Event{c[0]}, c[2])
	if Verify(cut) == 0 {
		t.Fatal("removed record not noticed")
	}
}
