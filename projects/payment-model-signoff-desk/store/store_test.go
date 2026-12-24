package store

import (
	"context"
	"errors"
	"fmt"
	"os"
	"strings"
	"sync"
	"testing"

	"signoffdesk/plan"
)

func open(t *testing.T) (*Store, string) {
	t.Helper()
	url := os.Getenv("DATABASE_URL")
	if url == "" {
		t.Fatal("set DATABASE_URL to a PostgreSQL database")
	}
	s, err := Open(context.Background(), url)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(s.Close)
	room := strings.ToLower(t.Name())
	if _, err := s.db.Exec(context.Background(), `delete from rooms where id like $1`, room+"%"); err != nil {
		t.Fatal(err)
	}
	if err := s.Enter(context.Background(), room); err != nil {
		t.Fatal(err)
	}
	return s, room
}

func first(t *testing.T, s *Store, room string) *Plan {
	t.Helper()
	l, err := s.List(context.Background(), room)
	if err != nil || len(l) == 0 {
		t.Fatal(l, err)
	}
	return l[0]
}

func q(id string) plan.Question  { x, _ := plan.FindQuestion(id); return x }
func sec(id string) plan.Section { x, _ := plan.FindSection(id); return x }

func status(p *Plan, id string) plan.Status {
	return plan.Assess(p.Values(), id, p.Bases()[id]).Status
}

func TestSampleOpensWithOneWithdrawnSignOff(t *testing.T) {
	s, room := open(t)
	l, _ := s.List(context.Background(), room)
	want := []map[string]plan.Status{
		{"timeline": plan.Holds, "participants": plan.Holds, "beneficiaries": plan.Holds, "payment": plan.Holds, "operations": plan.Holds, "evaluation": plan.Confirm},
		{"timeline": plan.Holds, "participants": plan.Holds, "beneficiaries": plan.Holds, "payment": plan.Holds, "operations": plan.Fix, "evaluation": plan.Open},
	}
	for i, m := range want {
		for id, st := range m {
			if got := status(l[i], id); got != st {
				t.Errorf("%s %s: %s, want %s", l[i].Name, id, got, st)
			}
		}
	}
}

func TestTwoPeopleSaveTheSameAnswer(t *testing.T) {
	s, room := open(t)
	ctx := context.Background()
	p := first(t, s, room)
	seen := p.Answers["first_payment"].Revision
	var wg sync.WaitGroup
	errs := make([]error, 8)
	for i := range errs {
		wg.Go(func() {
			_, errs[i] = s.Save(ctx, room, p.ID, q("first_payment"), fmt.Sprintf("2028-03-%02d", i+1), seen, plan.ModelLead)
		})
	}
	wg.Wait()
	saved, clash := 0, Conflict{}
	for _, err := range errs {
		if err == nil {
			saved++
		} else if !errors.As(err, &clash) {
			t.Fatal(err)
		}
	}
	if saved != 1 {
		t.Fatalf("%d saves went through, want exactly 1", saved)
	}
	now := first(t, s, room).Answers["first_payment"]
	if clash.Theirs.Value != now.Value || clash.Theirs.Revision != now.Revision {
		t.Errorf("the conflict shows %+v, stored is %+v", clash.Theirs, now)
	}
	if _, err := s.Save(ctx, room, p.ID, q("first_payment"), "2028-04-01", clash.Theirs.Revision, plan.ModelLead); err != nil {
		t.Errorf("saving over it after reading it: %v", err)
	}
}

func TestDifferentAnswersDoNotClash(t *testing.T) {
	s, room := open(t)
	ctx := context.Background()
	p := first(t, s, room)
	if _, err := s.Save(ctx, room, p.ID, q("first_payment"), "2028-03-01", p.Answers["first_payment"].Revision, "a"); err != nil {
		t.Fatal(err)
	}
	if _, err := s.Save(ctx, room, p.ID, q("pbpm"), "96.00", p.Answers["pbpm"].Revision, "b"); err != nil {
		t.Fatal(err)
	}
}

func TestSignOffRefusedForAnAnswerTheLeadHasNotSeen(t *testing.T) {
	s, room := open(t)
	ctx := context.Background()
	p := first(t, s, room)
	if _, err := s.Save(ctx, room, p.ID, q("perf_start"), "2027-12-15", p.Answers["perf_start"].Revision, "Timeline lead"); err != nil {
		t.Fatal(err)
	}
	var no Refusal
	if _, err := s.SignOff(ctx, room, p.ID, sec("payment"), p.Revision, "Payment lead"); !errors.As(err, &no) || !strings.Contains(no.Error(), "Performance period starts was set to December 15, 2027") {
		t.Fatalf("signed something unread: %v", err)
	}
	p = first(t, s, room)
	if p, err := s.SignOff(ctx, room, p.ID, sec("payment"), p.Revision, "Payment lead"); err != nil || status(p, "payment") != plan.Holds {
		t.Fatalf("%v", err)
	}
}

func TestClearance(t *testing.T) {
	s, room := open(t)
	ctx := context.Background()
	p := first(t, s, room)
	var no Refusal
	if _, err := s.Send(ctx, room, p.ID, p.Revision, "Model lead"); !errors.As(err, &no) || len(no.Reasons) != 1 || !strings.HasPrefix(no.Reasons[0], "Evaluation") {
		t.Fatalf("want one reason, Evaluation: %v", err)
	}
	p, err := s.SignOff(ctx, room, p.ID, sec("evaluation"), p.Revision, "Evaluation lead")
	if err != nil {
		t.Fatal(err)
	}
	seen := p.Revision
	var wg sync.WaitGroup
	errs := make([]error, 2)
	for i := range errs {
		wg.Go(func() { _, errs[i] = s.Send(ctx, room, p.ID, seen, "Model lead") })
	}
	wg.Wait()
	if (errs[0] == nil) == (errs[1] == nil) {
		t.Fatalf("a double click must send one package: %v", errs)
	}
	p = first(t, s, room)
	p, err = s.Save(ctx, room, p.ID, q("pbpm"), "96.00", p.Answers["pbpm"].Revision, "Payment lead")
	if err != nil {
		t.Fatal(err)
	}
	if len(p.Packages) != 1 || p.Packages[0].Answers["pbpm"] != "95.00" {
		t.Errorf("the package moved with the plan: %+v", p.Packages)
	}
	if e := p.Events[0]; e.Kind != "ANSWER" || strings.Join(e.Withdrew, ",") != "payment" {
		t.Errorf("history: %+v", e)
	}
}

func TestRoomsAreSeparate(t *testing.T) {
	s, room := open(t)
	ctx := context.Background()
	if err := s.Enter(ctx, room+"other"); err != nil {
		t.Fatal(err)
	}
	p := first(t, s, room)
	if _, err := s.Get(ctx, room+"other", p.ID); !errors.Is(err, ErrNoPlan) {
		t.Errorf("read across rooms: %v", err)
	}
	if _, err := s.Save(ctx, room+"other", p.ID, q("pbpm"), "1.00", p.Answers["pbpm"].Revision, "x"); !errors.Is(err, ErrNoPlan) {
		t.Errorf("wrote across rooms: %v", err)
	}
	if err := s.Reset(ctx, room+"other"); err != nil {
		t.Fatal(err)
	}
	if _, err := s.Get(ctx, room, p.ID); err != nil {
		t.Errorf("a reset next door removed the plan: %v", err)
	}
}

func TestBlankPlansAreLimited(t *testing.T) {
	s, room := open(t)
	ctx := context.Background()
	var no Refusal
	for _, bad := range []string{"", "  \n ", strings.Repeat("x", MaxName+1)} {
		if _, err := s.Create(ctx, room, bad); !errors.As(err, &no) {
			t.Errorf("%.10q accepted", bad)
		}
	}
	for i := 2; i < MaxPlansPerRoom; i++ {
		if p, err := s.Create(ctx, room, " Rural  hospital\nmodel "); err != nil || p.Name != "Rural hospital model" {
			t.Fatal(p, err)
		}
	}
	if _, err := s.Create(ctx, room, "one more"); !errors.As(err, &no) {
		t.Errorf("no limit: %v", err)
	}
}
