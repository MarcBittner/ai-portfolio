package engine

import (
	"context"
	"fmt"
	"math/rand"
	"os"
	"strings"
	"testing"
)

// Times in these logs are seconds after midnight, small enough to follow with a pencil.
func ag(at int, tenant string, accounts int) Event {
	return Event{At: at, Tenant: tenant, Kind: "aggregate", Accounts: accounts}
}

func who(at int, tenant, kind string, account int) Event {
	return Event{At: at, Tenant: tenant, Kind: kind, Account: account}
}

func done(t *testing.T, o *Outcome, i, want int) {
	t.Helper()
	if got := o.People[i].Done; got != want {
		t.Errorf("person %d done at %d, want %d", i, got, want)
	}
}

func TestOldestFirstMakesALeaverWaitForEveryPage(t *testing.T) {
	// Two pages of 90 s on one worker, then 4 s for the leaver.
	o := Run([]Event{ag(0, "A", 1000), who(10, "B", "leaver", 7)}, Policy{Workers: 1})
	done(t, o, 0, 184)
	if o.Jobs[0].Done != 180 || o.Busy != 184 {
		t.Errorf("job done %d, busy %d", o.Jobs[0].Done, o.Busy)
	}
}

func TestLeaversFirstOpensTheRaceAndTheGuardClosesIt(t *testing.T) {
	log := []Event{ag(0, "A", 1000), who(10, "A", "leaver", 700)}
	o := Run(log, Policy{Workers: 1, PeopleFirst: true})
	done(t, o, 0, 94) // after the running page, before the waiting one
	u := o.People[0].Undone
	if u == nil || *u != (Undone{Read: 0, Page: 2, Pages: 2, Written: 184}) {
		t.Fatalf("account 700 is on page 2, written at 184 with data from 0: got %+v", u)
	}
	g := Run(log, Policy{Workers: 1, PeopleFirst: true, Guard: true})
	if g.People[0].Undone != nil || g.Guarded != 1 || !g.People[0].Raced {
		t.Errorf("guarded: %+v, refused %d", g.People[0], g.Guarded)
	}
}

func TestAChangeAfterItsPageWasWrittenLasts(t *testing.T) {
	o := Run([]Event{ag(0, "A", 1000), who(10, "A", "leaver", 500)}, Policy{Workers: 1, PeopleFirst: true})
	if o.People[0].Undone != nil || o.People[0].Raced {
		t.Errorf("account 500 is the last on page 1, already written: %+v", o.People[0])
	}
}

func TestAReadAfterTheChangeIsNotOldData(t *testing.T) {
	for _, guard := range []bool{false, true} {
		o := Run([]Event{who(0, "A", "leaver", 7), ag(4, "A", 500)}, Policy{Workers: 1, Guard: guard})
		if o.People[0].Undone != nil || o.Guarded != 0 {
			t.Errorf("guard %v: %+v refused %d", guard, o.People[0], o.Guarded)
		}
	}
}

func TestOneTenantsPagesNeverTouchAnothersAccount(t *testing.T) {
	o := Run([]Event{ag(0, "A", 1000), who(10, "B", "leaver", 700)}, Policy{Workers: 1, PeopleFirst: true})
	if o.People[0].Undone != nil || o.People[0].Raced {
		t.Errorf("%+v", o.People[0])
	}
}

func TestTurnsLetASmallTenantInAfterOnePage(t *testing.T) {
	log := []Event{ag(0, "A", 1500), ag(1, "B", 500)}
	if o := Run(log, Policy{Workers: 1}); o.Jobs[1].Done != 360 {
		t.Errorf("oldest first: B done at %d, want 360", o.Jobs[1].Done)
	}
	if o := Run(log, Policy{Workers: 1, FairTurns: true}); o.Jobs[1].Done != 180 || o.Jobs[0].Done != 360 {
		t.Errorf("turns: B %d, A %d, want 180 and 360", o.Jobs[1].Done, o.Jobs[0].Done)
	}
}

func TestALimitLeavesAWorkerFree(t *testing.T) {
	o := Run([]Event{ag(0, "A", 1000), who(10, "B", "leaver", 7)}, Policy{Workers: 2, TenantCap: 1})
	done(t, o, 0, 14)
	if o.Jobs[0].Done != 180 {
		t.Errorf("one page after the other: %d, want 180", o.Jobs[0].Done)
	}
}

func TestReservedWorkersTakePeopleOnly(t *testing.T) {
	o := Run([]Event{ag(0, "A", 1000), who(10, "A", "leaver", 7)}, Policy{Workers: 2, Reserved: 1})
	done(t, o, 0, 14)
	if o.Jobs[0].Done != 180 {
		t.Errorf("only one worker for pages: %d, want 180", o.Jobs[0].Done)
	}
}

func TestRetriesWaitLongerAndKeepTheOrderPerAccount(t *testing.T) {
	leaver := who(0, "A", "leaver", 7)
	leaver.Fails = 2
	// 0 to 4 fails, again at 34 to 38 fails, again at 98 to 102 works. The return waits for it, account 8 does not.
	o := Run([]Event{leaver, who(5, "A", "joiner", 7), who(6, "A", "leaver", 8)}, Policy{Workers: 2})
	done(t, o, 0, 102)
	done(t, o, 1, 106)
	done(t, o, 2, 10)
	if o.People[0].Attempts != 3 {
		t.Errorf("attempts %d", o.People[0].Attempts)
	}
}

func TestGuardOnHalfTheWorkersIsNotEnough(t *testing.T) {
	// Worker 1 writes page 1, worker 2 page 2. Only worker 1 has the guard. Worker 3 is for people.
	log := []Event{ag(0, "A", 1000), who(1, "A", "leaver", 3), who(1, "A", "leaver", 700)}
	o := Run(log, Policy{Workers: 3, Reserved: 1, Guard: true, GuardedWorkers: 1})
	if o.People[0].Undone != nil || o.People[1].Undone == nil {
		t.Errorf("%+v", o.People)
	}
}

func TestAnyLogFinishesAndTheGuardHolds(t *testing.T) {
	r := rand.New(rand.NewSource(5))
	for n := range 400 {
		var log []Event
		at := 0
		for range 1 + r.Intn(40) {
			at += r.Intn(60)
			tenant := string(rune('A' + r.Intn(4)))
			switch r.Intn(4) {
			case 0:
				log = append(log, ag(at, tenant, 1+r.Intn(4000)))
			case 1:
				log = append(log, who(at, tenant, "joiner", 1+r.Intn(12)*300))
			default:
				e := who(at, tenant, "leaver", 1+r.Intn(12)*300)
				e.Fails = r.Intn(3)
				log = append(log, e)
			}
		}
		w := 1 + r.Intn(6)
		p := Policy{Workers: w, FairTurns: r.Intn(2) == 0, PeopleFirst: r.Intn(2) == 0, TenantCap: r.Intn(w + 1), Reserved: r.Intn(w), Guard: true}
		o := Run(log, p)
		latest := map[string]int{}
		for _, x := range o.People {
			k := fmt.Sprint(x.Tenant, x.Account)
			if x.Done < x.Asked+PersonSeconds || x.Undone != nil || x.Done < latest[k] {
				t.Fatalf("log %d, %+v: %+v", n, p, x)
			}
			latest[k] = x.Done
		}
		for _, j := range o.Jobs {
			if j.Done < j.Asked+PageSeconds {
				t.Fatalf("log %d: %+v", n, j)
			}
		}
		if o.Busy > (o.End-o.Start)*w {
			t.Fatalf("log %d: more work than workers", n)
		}
	}
}

var targets = Targets{LeaverMinutes: 15, JoinerMinutes: 60, JobMinutes: 240}

func sampleLog(t *testing.T) []Event {
	t.Helper()
	b, err := os.ReadFile("../web/sample.csv")
	if err != nil {
		t.Fatal(err)
	}
	log, err := ParseLog(string(b))
	if err != nil {
		t.Fatal(err)
	}
	return log
}

func advise(t *testing.T, log []Event, workers int, want Targets) Advice {
	t.Helper()
	a, err := Advise(context.Background(), log, workers, want)
	if err != nil {
		t.Fatal(err)
	}
	return a
}

func rollout(t *testing.T, log []Event, workers int, want Targets, guardFirst bool) []Stage {
	t.Helper()
	s, err := Rollout(context.Background(), log, workers, want, guardFirst)
	if err != nil {
		t.Fatal(err)
	}
	return s
}

func TestTheSampleMorning(t *testing.T) {
	log := sampleLog(t)
	today := Judge(Run(log, Policy{Workers: 24}), targets, 24)
	if today.Leavers != 44 || today.LateLeavers != 36 || today.Undone != 16 || today.UndoneOff != 12 {
		t.Errorf("today %+v", today)
	}
	lane := Judge(Run(log, Policy{Workers: 24, PeopleFirst: true}), targets, 24)
	if lane.LateLeavers != 0 || lane.Undone != 26 || lane.UndoneOff != 18 {
		t.Errorf("leavers first %+v", lane)
	}
	a := advise(t, log, 24, targets)
	if !a.Found || a.Changes != 2 || !a.Policy.PeopleFirst || !a.Policy.Guard || a.Tried != 96 {
		t.Errorf("advice %+v", a)
	}
	n, _ := WorkersNeeded(context.Background(), log, 24, targets, 480)
	if n != 224 || Judge(Run(log, Policy{Workers: n - 8}), targets, n-8).LateLeavers == 0 {
		t.Errorf("workers needed %d", n)
	}
}

func TestAdviceChangesWithTheTargets(t *testing.T) {
	log := sampleLog(t)
	if a := advise(t, log, 24, Targets{1, 60, 240}); !a.Found || a.Policy.Reserved == 0 {
		t.Errorf("a leaver target of one minute is shorter than a running page, so it needs reserved workers: %+v", a)
	}
	if a := advise(t, log, 24, Targets{15, 60, 60}); a.Found {
		t.Errorf("2,400 pages on 24 workers take 150 minutes, so 60 cannot be met: %+v", a)
	}
}

func verdicts(s []Stage) string {
	var out []string
	for _, x := range s {
		out = append(out, x.Verdict)
	}
	return strings.Join(out, ",")
}

func TestRolloutOrder(t *testing.T) {
	log := sampleLog(t)
	if got := verdicts(rollout(t, log, 24, targets, false)); got != "no evidence,stop,not reached,not reached,not reached" {
		t.Errorf("queue first: %s", got)
	}
	if got := verdicts(rollout(t, log, 24, targets, true)); got != "go on,go on,no evidence,go on,go on" {
		t.Errorf("guard first: %s", got)
	}
	one := []Event{who(0, "A", "leaver", 1)}
	if got := rollout(t, one, 1, targets, true); len(got) != 4 {
		t.Errorf("one tenant: %+v", got)
	}
}

func TestParseLog(t *testing.T) {
	log, err := ParseLog("at,tenant,kind,number\n09:01,B,Leaver,5,2\n 09:00:30 , A , aggregate , 501 \n")
	if err != nil || len(log) != 2 || log[0].At != 32430 || pagesOf(log[0]) != 2 || log[1].Fails != 2 {
		t.Fatalf("%+v %v", log, err)
	}
	for text, says := range map[string]string{
		"":                                  "empty",
		"at,tenant,kind,number":             "empty",
		"09:00,A,leaver":                    "line 1: needs four",
		"25:00,A,leaver,1":                  "not a time",
		"9,A,leaver,1":                      "not a time",
		"09:00,A,leaver,1\n09:00,A,mover,1": "line 2: kind",
		"09:00,A,leaver,0":                  "not a number",
		"09:00,A,leaver,1,9":                "fifth value",
		"09:00,,leaver,1":                   "tenant name",
		"09:00,A,aggregate,99999999999999":  "not a number",
		"09:00,\"A,leaver,1":                "quotes",
		"09:00,A,aggregate,6000000\n09:00,A,aggregate,1": "line 2: all aggregations",
		strings.Repeat("09:00,A,leaver,1\n", 2001):       "at most 2000 lines",
	} {
		if _, err := ParseLog(text); err == nil || !strings.Contains(err.Error(), says) {
			t.Errorf("%.40q: %v, want %q", text, err, says)
		}
	}
}
