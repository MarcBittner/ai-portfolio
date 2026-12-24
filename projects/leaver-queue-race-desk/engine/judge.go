package engine

import (
	"context"
	"sort"
	"strconv"
)

// Targets are the promises the platform makes.
type Targets struct {
	LeaverMinutes int `json:"leaver_minutes"`
	JoinerMinutes int `json:"joiner_minutes"`
	JobMinutes    int `json:"job_minutes"`
}

// Score is an outcome held against the targets.
type Score struct {
	Leavers     int `json:"leavers"`
	LateLeavers int `json:"late_leavers"`
	LateTenants int `json:"late_tenants"`
	WorstLeaver int `json:"worst_leaver"` // seconds
	Joiners     int `json:"joiners"`
	LateJoiners int `json:"late_joiners"`
	Undone      int `json:"undone"`
	UndoneOff   int `json:"undone_leavers"`
	Raced       int `json:"raced"`
	Guarded     int `json:"guarded"`
	LateJobs    int `json:"late_jobs"`
	WorstJob    int `json:"worst_job"` // seconds from asked to done
	IdlePercent int `json:"idle_percent"`
}

// Pass means every promise is kept and no change was written over.
func (s Score) Pass() bool {
	return s.LateLeavers == 0 && s.LateJoiners == 0 && s.Undone == 0 && s.LateJobs == 0
}

func Judge(o *Outcome, t Targets, workers int) Score {
	var s Score
	late := map[string]bool{}
	for _, p := range o.People {
		wait := p.Done - p.Asked
		if p.Kind == "leaver" {
			s.Leavers++
			s.WorstLeaver = max(s.WorstLeaver, wait)
			if wait > t.LeaverMinutes*60 {
				s.LateLeavers++
				late[p.Tenant] = true
			}
		} else {
			s.Joiners++
			if wait > t.JoinerMinutes*60 {
				s.LateJoiners++
			}
		}
		if p.Raced {
			s.Raced++
		}
		if p.Undone != nil {
			s.Undone++
			if p.Kind == "leaver" {
				s.UndoneOff++
			}
		}
	}
	for _, j := range o.Jobs {
		s.WorstJob = max(s.WorstJob, j.Done-j.Asked)
		if j.Done-j.Asked > t.JobMinutes*60 {
			s.LateJobs++
		}
	}
	s.LateTenants, s.Guarded = len(late), o.Guarded
	if span := (o.End - o.Start) * workers; span > 0 {
		s.IdlePercent = 100 - 100*o.Busy/span
	}
	return s
}

// Advice is the smallest change to today's policy that keeps every promise.
type Advice struct {
	Found   bool   `json:"found"`
	Policy  Policy `json:"policy"`
	Changes int    `json:"changes"`
	Score   Score  `json:"score"`
	Tried   int    `json:"tried"`
	Passed  int    `json:"passed"`
}

// Advise tries the combinations. Fewest changes win, then the shortest longest aggregation, then the fastest leaver.
// It gives up when ctx ends.
func Advise(ctx context.Context, events []Event, workers int, t Targets) (Advice, error) {
	caps, reserved := []int{0}, []int{0}
	for _, n := range []int{workers / 4, workers / 2} {
		if n > 0 {
			caps = append(caps, n)
		}
	}
	for _, n := range []int{1, 2, 4} {
		if n < workers {
			reserved = append(reserved, n)
		}
	}
	a := Advice{}
	for _, guard := range []bool{false, true} {
		for _, people := range []bool{false, true} {
			for _, fair := range []bool{false, true} {
				for _, c := range caps {
					for _, res := range reserved {
						if err := ctx.Err(); err != nil {
							return a, err
						}
						p := Policy{Workers: workers, FairTurns: fair, PeopleFirst: people, TenantCap: c, Reserved: res, Guard: guard}
						s := Judge(Run(events, p), t, workers)
						a.Tried++
						if !s.Pass() {
							continue
						}
						a.Passed++
						if n := changes(p); !a.Found || better(n, s, a) {
							a.Found, a.Policy, a.Changes, a.Score = true, p, n, s
						}
					}
				}
			}
		}
	}
	return a, nil
}

func better(n int, s Score, a Advice) bool {
	if n != a.Changes {
		return n < a.Changes
	}
	if s.WorstJob != a.Score.WorstJob {
		return s.WorstJob < a.Score.WorstJob
	}
	return s.WorstLeaver < a.Score.WorstLeaver
}

func changes(p Policy) int {
	n := 0
	for _, on := range []bool{p.FairTurns, p.PeopleFirst, p.TenantCap > 0, p.Reserved > 0, p.Guard} {
		if on {
			n++
		}
	}
	return n
}

// WorkersNeeded is how many workers one plain queue needs before no leaver is late, in steps of 8. 0: more than limit.
func WorkersNeeded(ctx context.Context, events []Event, from int, t Targets, limit int) (int, error) {
	for w := from; w <= limit; w += 8 {
		if err := ctx.Err(); err != nil {
			return 0, err
		}
		if Judge(Run(events, Policy{Workers: w}), t, w).LateLeavers == 0 {
			return w, nil
		}
	}
	return 0, nil
}

// Stage is one step of a rollout, replayed on the same log.
type Stage struct {
	Name    string `json:"name"`
	Late    int    `json:"late_leavers"`
	Undone  int    `json:"undone"`
	Tested  int    `json:"tested"` // changes of the tenants in this stage that raced an older read
	Verdict string `json:"verdict"`
}

// Rollout replays the stages in one of two orders and stops at the first one with
// more late leavers or more changes written over than today.
// Both parts of the change ship to the same workers, but not at the same moment.
func Rollout(ctx context.Context, events []Event, workers int, t Targets, guardFirst bool) ([]Stage, error) {
	today := Judge(Run(events, Policy{Workers: workers}), t, workers)
	small := quietest(events)
	type step struct {
		name string
		p    Policy
		only []string
	}
	guard := func(share int, people bool) step {
		n := max(1, workers*share/100)
		name := map[bool]string{false: "Write guard on ", true: "Leavers first for all, write guard on "}[people]
		return step{name + strconv.Itoa(n) + " of " + strconv.Itoa(workers) + " workers", Policy{Workers: workers, Guard: true, GuardedWorkers: n, PeopleFirst: people}, nil}
	}
	lane := func(name string, only []string, guarded bool) step {
		return step{name, Policy{Workers: workers, PeopleFirst: true, OnlyTenants: only, Guard: guarded}, only}
	}
	var steps []step
	if guardFirst {
		steps = []step{guard(25, false), guard(100, false)}
	}
	steps = append(steps, lane("Leavers first for "+small[0]+", the quietest tenant", small[:1], guardFirst))
	if len(small) > 2 {
		half := small[:(len(small)+1)/2]
		steps = append(steps, lane("Leavers first for the "+strconv.Itoa(len(half))+" quietest tenants", half, guardFirst))
	}
	steps = append(steps, lane("Leavers first for all "+strconv.Itoa(len(small))+" tenants", nil, guardFirst))
	if !guardFirst {
		steps = append(steps, guard(25, true), guard(100, true))
	}
	var out []Stage
	stopped := false
	for _, st := range steps {
		if err := ctx.Err(); err != nil {
			return nil, err
		}
		if stopped {
			out = append(out, Stage{Name: st.name, Verdict: "not reached"})
			continue
		}
		o := Run(events, st.p)
		s := Judge(o, t, workers)
		in := map[string]bool{}
		for _, x := range st.only {
			in[x] = true
		}
		tested := 0
		for _, p := range o.People {
			if p.Raced && (st.only == nil || in[p.Tenant]) {
				tested++
			}
		}
		v := "go on"
		switch {
		case s.Undone > today.Undone || s.LateLeavers > today.LateLeavers:
			v, stopped = "stop", true
		case tested == 0:
			v = "no evidence"
		}
		out = append(out, Stage{st.name, s.LateLeavers, s.Undone, tested, v})
	}
	return out, nil
}

// quietest lists tenants by how many accounts they aggregate, the way a careful team would pick a first canary.
func quietest(events []Event) []string {
	size := map[string]int{}
	var names []string
	for _, e := range events {
		if _, ok := size[e.Tenant]; !ok {
			names = append(names, e.Tenant)
		}
		size[e.Tenant] += e.Accounts
	}
	sort.SliceStable(names, func(i, j int) bool { return size[names[i]] < size[names[j]] })
	return names
}
