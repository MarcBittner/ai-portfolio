package authz

import "testing"

func TestRoles(t *testing.T) {
	cases := []struct {
		who  string
		act  Action
		want bool
	}{
		{"priya", SellIdle, true}, {"sam", FixNodes, true}, {"sam", SellIdle, false},
		{"lin", RunJobs, true}, {"lin", ViewSpend, false}, {"dana", ViewSpend, true}, {"dana", RunJobs, false},
	}
	for _, c := range cases {
		p, _ := Find(c.who)
		if got := Allowed(p, c.act); got != c.want {
			t.Errorf("%s %s = %v, want %v", c.who, c.act, got, c.want)
		}
	}
}

func TestGroupFromAnotherOrgGrantsNothing(t *testing.T) {
	p := Person{Org: "quartz", Groups: []string{"gpu-admins"}}
	if Allowed(p, ViewFleet) {
		t.Fatal("a group name from another org must not map to a role")
	}
}

func TestTamperedTokenRejected(t *testing.T) {
	s := NewSigner()
	lin, _ := Find("lin")
	tok := s.Issue(lin)
	if _, err := s.Verify(tok); err != nil {
		t.Fatal(err)
	}
	if _, err := s.Verify("x" + tok); err == nil {
		t.Fatal("tampered token accepted")
	}
	if _, err := NewSigner().Verify(tok); err == nil {
		t.Fatal("token from another key accepted")
	}
}
