package ingest

import "testing"

func load() *Pipeline {
	p := New()
	for _, r := range Sample() {
		p.Receive(r)
	}
	return p
}

func TestEveryRecordAccountedFor(t *testing.T) {
	p := load()
	if got := len(p.Accepted) + len(p.Quarantine) + p.Duplicates; got != len(Sample()) {
		t.Fatalf("accounted %d of %d", got, len(Sample()))
	}
	if p.Duplicates == 0 || len(p.Quarantine) == 0 {
		t.Fatal("sample should hold duplicates and bad rows")
	}
}

func TestResendChangesNothing(t *testing.T) {
	p := load()
	sum, n := p.Checksum(), len(p.Quarantine)
	for _, r := range Sample() {
		p.Receive(r)
	}
	if p.Checksum() != sum || len(p.Quarantine) != n {
		t.Fatal("resending a feed changed the store")
	}
}

func TestApproveReleasesAndReplayMatches(t *testing.T) {
	p := load()
	before := len(p.Accepted)
	released, still := p.Approve(Rule{"cedar-clinics", "GLU-SER", "mmol/L", "2345-7", 18.016}, "reviewer")
	if released == 0 || still != 0 || len(p.Accepted) != before+released {
		t.Fatalf("released %d still %d", released, still)
	}
	q := Replay(p.Log)
	if q.Checksum() != p.Checksum() || len(q.Quarantine) != len(p.Quarantine) || q.Duplicates != p.Duplicates {
		t.Fatal("replay differs from the live store")
	}
}

func TestRuleStaysInsideItsTenant(t *testing.T) {
	p := load()
	released, _ := p.Approve(Rule{"atlas-research", "GLU-SER", "mmol/L", "2345-7", 18.016}, "reviewer")
	if released != 0 {
		t.Fatal("one customer's rule released another customer's records")
	}
}

func TestNonFiniteValueRefused(t *testing.T) {
	for _, v := range []string{"NaN", "Inf", ""} {
		if _, why := check(Record{Patient: "p", Value: v, Observed: "2026-01-01", Code: "718-7", Unit: "g/dL"}, nil); why != ReasonValue {
			t.Fatalf("%q: %q", v, why)
		}
	}
}
