package report

import (
	"strings"
	"testing"

	"hunter/internal/hunt"
)

func TestDedupeAndSignature(t *testing.T) {
	f := hunt.Finding{Verdict: "confirmed", Class: "ssrf", File: "a.go", Func: "F", CodeHash: "h", Input: "p1"}
	g := f
	g.Input = "p2"
	d := hunt.Finding{Verdict: "dismissed"}
	r := Build([]hunt.Finding{f, g, d})
	if len(r) != 1 {
		t.Fatal(len(r))
	}
	s := NewSigner()
	doc, sig := s.Sign(r)
	if !s.Verify(doc, sig) || s.Verify(strings.Replace(doc, "ssrf", "none", 1), sig) {
		t.Fatal("signature check")
	}
}
