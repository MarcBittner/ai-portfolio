package guard

import (
	"context"
	"errors"
	"testing"

	"costguard/internal/costs"
	"costguard/internal/llm"
)

type fake struct {
	r   llm.Reply
	err error
}

func (f fake) Chat(context.Context, string, string, string, int) (llm.Reply, error) {
	return f.r, f.err
}

func TestDetectFindsSeededAndNothingElse(t *testing.T) {
	fs := Detect(costs.Seed())
	got := map[string]Finding{}
	for _, f := range fs {
		got[f.ID] = f
	}
	for _, id := range answerKey {
		if _, ok := got[id]; !ok {
			t.Errorf("missing %s", id)
		}
	}
	if len(fs) != len(answerKey) {
		t.Errorf("findings = %d, want %d", len(fs), len(answerKey))
	}
	if got["idle-ml-research"].Saving != 3_300_000 {
		t.Errorf("idle saving = %d", got["idle-ml-research"].Saving)
	}
	if got["orphan-platform"].Saving != 234_000 {
		t.Errorf("orphan saving = %d", got["orphan-platform"].Saving)
	}
}

func TestSpikeOnIdleServiceIsMergedIntoIdleFinding(t *testing.T) {
	for _, f := range Detect(costs.Seed()) {
		if f.Kind == "spike" && f.Team == "ml-research" {
			t.Fatalf("gpu spike double-reported: %s", f.ID)
		}
	}
}

func TestForecastArithmetic(t *testing.T) {
	e := costs.Seed()
	b := e.Burn("payments", 0)
	var mtd int64
	for d := 1; d <= costs.Today; d++ {
		mtd += e.DayTotal("payments", d)
	}
	if b.MTD != mtd {
		t.Fatalf("mtd %d != %d", b.MTD, mtd)
	}
	if b.Forecast != b.MTD+b.Run7*12 {
		t.Fatal("forecast formula")
	}
	if costs.Dollars(123456789) != "$1,234,567" || costs.Dollars(-250) != "-$2" {
		t.Fatal("dollars format")
	}
}

func TestApplyNeedsApprovalAndSplit(t *testing.T) {
	s := New()
	if err := s.Apply("orphan-platform"); !errors.Is(err, ErrRefused) {
		t.Fatalf("apply before approve: %v", err)
	}
	s.Approve("idle-ml-research", "a")
	if err := s.Apply("idle-ml-research"); !errors.Is(err, ErrRefused) {
		t.Fatalf("4 resources applied in one change: %v", err)
	}
	before := s.Burns()[3].Forecast
	if err := s.Split("idle-ml-research"); err != nil {
		t.Fatal(err)
	}
	if err := s.Apply("idle-ml-research.1"); !errors.Is(err, ErrRefused) {
		t.Fatalf("approval must not carry over to the parts: %v", err)
	}
	s2 := New()
	if err := s2.Split("idle-ml-research"); err != nil {
		t.Fatal(err)
	}
	for _, id := range []string{"idle-ml-research.1", "idle-ml-research.2"} {
		s2.Approve(id, "a")
		if err := s2.Apply(id); err != nil {
			t.Fatal(id, err)
		}
	}
	after := s2.Burns()[3].Forecast
	if before-after != 3_300_000/30*12 {
		t.Fatalf("forecast fell by %d", before-after)
	}
	f1, _ := s2.Get("idle-ml-research.1")
	f2, _ := s2.Get("idle-ml-research.2")
	if f1.Saving+f2.Saving != 3_300_000 {
		t.Fatalf("split savings %d + %d", f1.Saving, f2.Saving)
	}
	if len(s2.Audit()) != 5 {
		t.Fatalf("audit = %d", len(s2.Audit()))
	}
}

func TestPolicy(t *testing.T) {
	s := New()
	cases := []struct {
		r    Request
		want string
	}{
		{Request{"payments", "c6i.2xlarge", 12, 3}, Allow},
		{Request{"platform", "r6i.2xlarge", 40, 12}, Need},
		{Request{"ml-research", "g5.2xlarge", 4, 10}, Deny},
		{Request{"growth", "g5.2xlarge", 1, 1}, Deny},
		{Request{"payments", "nope.big", 1, 1}, Deny},
		{Request{"payments", "m6i.xlarge", 0, 1}, Deny},
		{Request{"ghost", "m6i.xlarge", 1, 1}, Deny},
	}
	for _, c := range cases {
		if v := Evaluate(s.Env(), s.Burns()[teamIndex(s, c.r.Team)].Forecast, c.r); v.Decision != c.want {
			t.Errorf("%s: %s (%v), want %s", c.r, v.Decision, v.Reasons, c.want)
		}
	}
}

func TestRemediationUnlocksRequest(t *testing.T) {
	s := New()
	req := Request{"ml-research", "g5.2xlarge", 4, 10}
	if p := s.Submit(req); p.Verdict.Decision != Deny {
		t.Fatalf("before: %s", p.Verdict.Decision)
	}
	s.Split("idle-ml-research")
	for _, id := range []string{"idle-ml-research.1", "idle-ml-research.2"} {
		s.Approve(id, "a")
		s.Apply(id)
	}
	p := s.Submit(req)
	if p.Verdict.Decision != Need {
		t.Fatalf("after: %s %v", p.Verdict.Decision, p.Verdict.Reasons)
	}
	if err := s.Decide(p.ID, "a"); err != nil {
		t.Fatal(err)
	}
	if err := s.Decide("req-1", "a"); !errors.Is(err, ErrRefused) {
		t.Fatalf("denied request must not be grantable: %v", err)
	}
}

func TestMonthCostClipsToRemainingDays(t *testing.T) {
	if a, b := (Request{"x", "m6i.xlarge", 1, 12}).MonthCost(), (Request{"x", "m6i.xlarge", 1, 60}).MonthCost(); a != b {
		t.Fatal("days beyond month end must not be charged to this month")
	}
}

func TestParseText(t *testing.T) {
	r, err := ParseText("need 3 t3.medium for 2 weeks", "growth")
	if err != nil || r != (Request{"growth", "t3.medium", 3, 14}) {
		t.Fatalf("%v %v", r, err)
	}
	for _, bad := range []string{"hello there", "search wants servers", "search 3 m6i.xlarge"} {
		if _, err := ParseText(bad, ""); err == nil {
			t.Errorf("parsed %q", bad)
		}
	}
}

func TestDraftValidator(t *testing.T) {
	e := costs.Seed()
	fs := Detect(e)
	var f Finding
	for _, x := range fs {
		if x.ID == "orphan-platform" {
			f = x
		}
	}
	good := fake{r: llm.Reply{Text: "Delete vol-orphan-1 and vol-orphan-2 to save $2,340.", Tier: "fallback", Label: "qwen"}}
	if n := Draft(context.Background(), e, good, f, "v"); n.Source != "model" {
		t.Fatalf("good draft rejected: %+v", n)
	}
	bad := fake{r: llm.Reply{Text: "Delete vol-payments-data to save $9,999.", Tier: "fallback", Label: "qwen"}}
	n := Draft(context.Background(), e, bad, f, "v")
	if n.Source != "template" || n.Note == "" {
		t.Fatalf("bad draft accepted: %+v", n)
	}
	for _, c := range []fake{{err: errors.New("boom")}, {r: llm.Reply{Text: "canned", Tier: "offline"}}} {
		if n := Draft(context.Background(), e, c, f, "v"); n.Source != "template" {
			t.Fatalf("%+v", n)
		}
	}
	if n := Draft(context.Background(), e, nil, f, "v"); n.Source != "template" {
		t.Fatal("nil model must use the template")
	}
}

func TestParseWithModel(t *testing.T) {
	e := costs.Seed()
	ctx := context.Background()
	m := func(s string) fake { return fake{r: llm.Reply{Text: s, Tier: "fallback", Label: "q"}} }
	p := Parse(ctx, e, m(`{"team":"search","instance":"m6i.xlarge","count":9,"days":5}`), "search needs 6 m6i.xlarge for 5 days", "", "v")
	if p.Req.Count != 6 || p.Source != "rules" || p.Note == "" {
		t.Fatalf("model disagreement must not win: %+v", p)
	}
	p = Parse(ctx, e, m(`Sure: {"team":"payments","instance":"m6i.xlarge","count":2,"days":4}`), "a couple of big boxes for a few days", "", "v")
	if p.Source != "model" || p.Req.Count != 2 {
		t.Fatalf("model fallback: %+v", p)
	}
	p = Parse(ctx, e, m(`{"team":"mallory","instance":"m6i.xlarge","count":2,"days":4}`), "give me boxes", "", "v")
	if p.Err == "" {
		t.Fatal("unknown team must be an error")
	}
}

func TestEvalPasses(t *testing.T) {
	if r := Eval(); !r.Pass {
		t.Fatal(r.String())
	}
}

func TestModelQuotedIntegersAndNullTeam(t *testing.T) {
	e := costs.Seed()
	m := fake{r: llm.Reply{Text: "{\n \"team\": null,\n \"instance\": \"g5.2xlarge\",\n \"count\": \"4\",\n \"days\": \"10\"\n}", Tier: "fallback"}}
	p := Parse(context.Background(), e, m, "four of the g5.2xlarge for ten days", "ml-research", "v")
	if p.Err != "" || p.Source != "model" || p.Req != (Request{"ml-research", "g5.2xlarge", 4, 10}) {
		t.Fatalf("%+v", p)
	}
	if _, err := fromModel(`{"team":"search","instance":"m6i.xlarge","count":"4","days":10}`, e, ""); err != nil {
		t.Fatal(err)
	}
}
