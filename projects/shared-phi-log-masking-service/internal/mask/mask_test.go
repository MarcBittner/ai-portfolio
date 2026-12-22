package mask

import (
	"strings"
	"testing"
)

var all = Policy{Detect: Kinds, Replace: "label"}

func TestLine(t *testing.T) {
	m := New([]byte("k"))
	for _, c := range []struct{ name, in, want string }{
		{"mbi", "mbi=3GH5TU7WY22 ok", "mbi=[MBI] ok"},
		{"mbi with dashes, lower case", "for 4tc8-re2-fh90.", "for [MBI]."},
		{"excluded letter S is not an mbi", "ref 3SH5TU7WY22", "ref 3SH5TU7WY22"},
		{"order number is not an mbi", "order 12345678901", "order 12345678901"},
		{"ssn", "ssn=900-12-3456", "ssn=[SSN]"},
		{"dob keeps the key", `{"birthDate":"1951-11-23"}`, `{"birthDate":"[DOB]"}`},
		{"a date that is not a birth date stays", "served 2026-01-02", "served 2026-01-02"},
		{"email", "to=pat@example.org", "to=[EMAIL]"},
	} {
		if got, _ := m.Line(c.in, all); got != c.want {
			t.Errorf("%s: got %q want %q", c.name, got, c.want)
		}
	}
}

func TestTokenIsStableForOneBeneficiary(t *testing.T) {
	m := New([]byte("k"))
	p := Policy{Detect: Kinds, Replace: "token"}
	a, _ := m.Line("3GH5TU7WY22", p)
	b, _ := m.Line("3gh5-tu7-wy22", p)
	c, _ := m.Line("7KM2NP4QR18", p)
	if a != b || a == c || !strings.HasPrefix(a, "[MBI:") {
		t.Fatalf("tokens %q %q %q", a, b, c)
	}
}

func TestSkippedField(t *testing.T) {
	p := all
	p.SkipFields = []string{"note"}
	got, _ := New(nil).Line(`mbi=3GH5TU7WY22 note="member 7KM2NP4QR18 called"`, p)
	if want := `mbi=[MBI] note="member 7KM2NP4QR18 called"`; got != want {
		t.Fatalf("got %q", got)
	}
}

func TestCompare(t *testing.T) {
	m := New([]byte("k"))
	team, _ := TeamByID("claims-intake")
	with := func(f func(*Policy)) Policy {
		p := team.Policy
		p.Detect = append([]string{}, p.Detect...)
		p.SkipFields = append([]string{}, p.SkipFields...)
		f(&p)
		return p
	}
	for _, c := range []struct {
		name, verdict string
		exposed       int
		proposed      Policy
	}{
		{"no change", "safe", 0, with(func(*Policy) {})},
		{"skip the note field", "block", 2, with(func(p *Policy) { p.SkipFields = append(p.SkipFields, "note") })},
		{"stop masking birth dates", "needs a reason", 1, with(func(p *Policy) { p.Detect = []string{"mbi", "ssn"} })},
		{"labels instead of tokens", "safe", 0, with(func(p *Policy) { p.Replace = "label" })},
		{"mbi off", "block", 3, with(func(p *Policy) { p.Detect = []string{"ssn", "dob"} })},
	} {
		r := m.Compare(team.Sample, team.Policy, c.proposed)
		if r.Verdict != c.verdict || r.Exposed != c.exposed {
			t.Errorf("%s: %s/%d want %s/%d", c.name, r.Verdict, r.Exposed, c.verdict, c.exposed)
		}
	}
}

func TestSampleTrafficIsFullyMasked(t *testing.T) {
	for _, team := range Teams {
		for _, line := range team.Sample {
			out, _ := New([]byte("k")).Line(line, team.Policy)
			if left := Find(out, team.Policy.Detect); len(left) != 0 {
				t.Errorf("%s: %q still holds %v", team.ID, out, left)
			}
		}
	}
}
