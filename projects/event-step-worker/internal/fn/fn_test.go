package fn

import "testing"

func TestLabels(t *testing.T) {
	if l, ok := ParseLabel("Outage."); !ok || l != "outage" {
		t.Fatal(l, ok)
	}
	if _, ok := ParseLabel("billing or outage"); ok {
		t.Fatal("ambiguous reply accepted")
	}
	if _, ok := ParseLabel("refund request"); ok {
		t.Fatal("unknown label accepted")
	}
	if RuleLabel("Checkout is returning 500") != "outage" {
		t.Fatal("rule")
	}
}
