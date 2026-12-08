package advisor

import (
	"context"
	"errors"
	"strings"
	"testing"

	"loyaltyledger/internal/llm"
)

func newAdv(t *testing.T) *Advisor {
	t.Helper()
	a, err := New(t.TempDir())
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(a.Close)
	return a
}

func byID(t *testing.T, a *Advisor, id string) *Finding {
	t.Helper()
	f, err := a.Get(id)
	if err != nil {
		t.Fatalf("%s: %v", id, err)
	}
	return f
}

func TestFindingsExact(t *testing.T) {
	a := newAdv(t)
	fs, _ := a.Findings()
	if len(fs) != 5 {
		t.Fatalf("%d findings", len(fs))
	}
	want := map[string]struct {
		pts     int64
		blocked bool
	}{
		"balance_drift-2104":   {300, false},
		"duplicate_earn-2211":  {800, false},
		"orphan_reversal-2318": {0, false},
		"missed_expiry-2425":   {600, false},
		"tier_mismatch-cohort": {0, true},
	}
	for _, f := range fs {
		w, ok := want[f.ID]
		if !ok || f.Points != w.pts || f.Blast.Blocked != w.blocked {
			t.Errorf("%s: points=%d blocked=%v", f.ID, f.Points, f.Blast.Blocked)
		}
	}
	d := byID(t, a, "duplicate_earn-2211")
	if d.Entries[0].Points != -800 || d.Patches[0].From != "1900" || d.Patches[0].To != "1100" {
		t.Errorf("%+v %+v", d.Entries, d.Patches)
	}
	m := byID(t, a, "missed_expiry-2425")
	if m.Patches[0].To != "700" {
		t.Errorf("%+v", m.Patches)
	}
}

func TestApprovalRequiredBeforeApply(t *testing.T) {
	a := newAdv(t)
	id := "duplicate_earn-2211"
	if err := a.Apply(id); !errors.Is(err, ErrNotApproved) {
		t.Fatalf("got %v", err)
	}
	if err := a.Approve(id, "x"); err != nil {
		t.Fatal(err)
	}
	if err := a.Apply(id); err != nil {
		t.Fatal(err)
	}
	if err := a.Apply(id); !errors.Is(err, ErrState) {
		t.Fatalf("second apply: %v", err)
	}
	f := byID(t, a, id)
	if f.Status != StatusDone {
		t.Fatal(f.Status)
	}
	fs, _ := a.Findings()
	open := 0
	for _, f := range fs {
		if f.Status != StatusDone {
			open++
		}
	}
	if open != 4 {
		t.Fatalf("the fixed problem must disappear from a fresh replay, %d open", open)
	}
	st, _ := a.Stats()
	if st.Entries != 4364 {
		t.Fatalf("one corrective entry appended, got %d entries", st.Entries)
	}
}

func TestBlastRadiusBlocksAndSplitUnblocks(t *testing.T) {
	a := newAdv(t)
	id := "tier_mismatch-cohort"
	if err := a.Approve(id, "x"); !errors.Is(err, ErrBlocked) {
		t.Fatalf("got %v", err)
	}
	if err := a.Apply(id); !errors.Is(err, ErrBlocked) {
		t.Fatalf("got %v", err)
	}
	if err := a.Split(id); err != nil {
		t.Fatal(err)
	}
	if err := a.Split("duplicate_earn-2211"); !errors.Is(err, ErrState) {
		t.Fatalf("only a blocked cohort can be split: %v", err)
	}
	for _, c := range []string{"tier_mismatch-m1001", "tier_mismatch-m1011"} {
		f := byID(t, a, c)
		if f.Blast.Blocked {
			t.Fatalf("%s still blocked", c)
		}
		if err := a.Approve(c, "x"); err != nil {
			t.Fatal(err)
		}
		if err := a.Apply(c); err != nil {
			t.Fatal(err)
		}
	}
	if byID(t, a, "tier_mismatch-m1001").Blast.Members != 10 {
		t.Fatal("first change set should hold 10 members")
	}
}

func TestPointsLimitBlocks(t *testing.T) {
	f := &Finding{Members: []uint32{1}, Points: MaxPoints + 1}
	blast(f)
	if !f.Blast.Blocked {
		t.Fatal("over the points limit must block")
	}
	f.Points = MaxPoints
	blast(f)
	if f.Blast.Blocked {
		t.Fatal("at the limit is allowed")
	}
}

func TestResetRestoresProblems(t *testing.T) {
	a := newAdv(t)
	a.Approve("missed_expiry-2425", "x")
	a.Apply("missed_expiry-2425")
	if err := a.Reset(); err != nil {
		t.Fatal(err)
	}
	if f := byID(t, a, "missed_expiry-2425"); f.Status != StatusOpen {
		t.Fatal(f.Status)
	}
	if len(a.Audit()) != 0 {
		t.Fatal("audit should reset")
	}
}

func TestEvalGate(t *testing.T) {
	r, err := Eval()
	if err != nil {
		t.Fatal(err)
	}
	if !r.Pass {
		t.Fatal(r.String())
	}
	if len(r.Classes) != 5 || r.DecoysTotal != 5 {
		t.Fatal(r.String())
	}
}

type fake struct {
	r   llm.Reply
	err error
}

func (f fake) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return f.r, f.err
}

func TestNarrateRules(t *testing.T) {
	facts := "member 2211: balance 1900 becomes 1,100 after removing 800."
	cases := []struct {
		name   string
		c      llm.Chatter
		source string
	}{
		{"no gateway", nil, "template"},
		{"busy", fake{err: llm.ErrBusy}, "template"},
		{"offline tier", fake{r: llm.Reply{Text: "x", Tier: "offline"}}, "template"},
		{"faithful", fake{r: llm.Reply{Text: "Remove 800 so 1900 becomes 1100.", Tier: "fallback", Label: "small model"}}, "model:fallback"},
		{"invented number", fake{r: llm.Reply{Text: "Remove 850.", Tier: "fallback"}}, "template"},
	}
	for _, c := range cases {
		n := Narrate(context.Background(), c.c, SystemFinding, facts, "v", 60)
		if n.Source != c.source {
			t.Errorf("%s: %s", c.name, n.Source)
		}
		if c.source == "template" && (n.Text != facts || n.Note == "") {
			t.Errorf("%s: template must carry the facts and a reason", c.name)
		}
	}
	if !strings.Contains(Narrate(context.Background(), fake{r: llm.Reply{Text: "Remove 850.", Tier: "fallback"}}, SystemFinding, facts, "v", 60).Note, "850") {
		t.Error("rejection note should name the number")
	}
}

func TestCapacityExactNumbers(t *testing.T) {
	ls := Project(DefaultCap(49))
	want := []struct{ total, perYear, pages, lines int64 }{
		{88119, 17623, 6, 289},
		{56228, 11215, 3, 185},
		{56343, 11329, 1, 1},
	}
	for i, w := range want {
		l := ls[i]
		if l.TotalBytes>>20 != w.total || l.BytesPerYear>>20 != w.perYear || l.ReadPages != w.pages || l.ReadLines != w.lines {
			t.Errorf("%s: %d %d %d %d", l.Name, l.TotalBytes>>20, l.BytesPerYear>>20, l.ReadPages, l.ReadLines)
		}
	}
	if !strings.Contains(CapFacts(DefaultCap(49)), "88119 MiB") {
		t.Error("facts text must carry the computed numbers")
	}
}
