package audit

import "testing"

func TestChain(t *testing.T) {
	var l Log
	l.Add("hunter", "read a.go", "ok")
	l.Add("operator", "read a.go", "denied")
	l.Add("hunter", "done", "ok")
	e := l.Entries()
	if Verify(e) != 0 {
		t.Fatal("clean chain rejected")
	}
	e[1].Result = "ok"
	if got := Verify(e); got != 2 {
		t.Fatal("edit not found:", got)
	}
	e = l.Entries()
	if got := Verify(append(e[:1], e[2:]...)); got != 2 {
		t.Fatal("deletion not found:", got)
	}
}
