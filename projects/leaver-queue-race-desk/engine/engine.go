package engine

import (
	"container/heap"
	"sort"
)

// Policy is how the shared workers choose their next piece of work, and how pages are written.
type Policy struct {
	Workers     int  `json:"workers"`
	FairTurns   bool `json:"fair_turns"`   // the tenant with the fewest busy workers is next, not the oldest request
	PeopleFirst bool `json:"people_first"` // leavers and joiners go ahead of aggregation pages
	TenantCap   int  `json:"tenant_cap"`   // most workers one tenant's pages may hold, 0 for no limit
	Reserved    int  `json:"reserved"`     // workers that take leavers and joiners only
	Guard       bool `json:"guard"`        // a page may not overwrite a change made after its data was read

	// Rollout stages: only some tenants have PeopleFirst, only some workers have the guard.
	OnlyTenants    []string `json:"-"`
	GuardedWorkers int      `json:"-"`
}

// Person is what happened to one leaver or joiner.
type Person struct {
	Tenant   string `json:"tenant"`
	Kind     string `json:"kind"`
	Account  int    `json:"account"`
	Asked    int    `json:"asked"`
	Done     int    `json:"done"`
	Attempts int    `json:"attempts"`
	// Raced: an older read of this account was still waiting to be written when the change was made.
	Raced  bool    `json:"raced"`
	Undone *Undone `json:"undone,omitempty"`
}

// Undone is a change that a page with older data wrote over.
type Undone struct {
	Read    int `json:"read"`
	Page    int `json:"page"`
	Pages   int `json:"pages"`
	Written int `json:"written"`
}

// Job is one aggregation.
type Job struct {
	Tenant   string `json:"tenant"`
	Accounts int    `json:"accounts"`
	Pages    int    `json:"pages"`
	Asked    int    `json:"asked"`
	Started  int    `json:"started"`
	Done     int    `json:"done"`
}

// Outcome is a finished replay.
type Outcome struct {
	People  []Person `json:"people"`
	Jobs    []Job    `json:"jobs"`
	Guarded int      `json:"guarded"` // stale values the guard refused
	Start   int      `json:"start"`
	End     int      `json:"end"`
	Busy    int      `json:"busy"` // worker seconds spent working
}

type key struct{ tenant, account int }

type task struct {
	seq, tenant int
	person      int // index into people, -1 for a page
	job, page   int
	attempt     int
	worker      int
	at          int // when it finishes, or when a retry is due
}

type byTime []*task

func (h byTime) Len() int { return len(h) }
func (h byTime) Less(i, j int) bool {
	return h[i].at < h[j].at || h[i].at == h[j].at && h[i].seq < h[j].seq
}
func (h byTime) Swap(i, j int) { h[i], h[j] = h[j], h[i] }
func (h *byTime) Push(x any)   { *h = append(*h, x.(*task)) }
func (h *byTime) Pop() any {
	old := *h
	x := old[len(old)-1]
	*h = old[:len(old)-1]
	return x
}

type queue struct {
	people []*task
	pages  []*task
	lane   bool
	busy   int // workers on this tenant's pages
	served int // when this tenant last got a turn
}

type record struct {
	active  bool
	changed int // when a leaver or joiner last changed it, -1 for never
	last    int // the person whose change that was
}

type replay struct {
	p       Policy
	events  []Event
	fails   []int
	out     *Outcome
	queues  []*queue
	idle    []bool
	running byTime
	retries byTime
	locked  map[key]bool // one change per account at a time, in the order asked
	source  map[key]bool // what the connected system says
	records map[key]*record
	seen    []map[int]bool // per job: what its read saw, for accounts that somebody changes
	named   [][]int        // per tenant: the accounts that somebody changes, in order
	left    []int
	turn    int
}

// Run replays the log. Time is virtual: the same log and policy give the same outcome.
func Run(events []Event, p Policy) *Outcome {
	r := &replay{
		p: p, events: events, out: &Outcome{People: []Person{}, Jobs: []Job{}, Start: events[0].At},
		idle: make([]bool, p.Workers), locked: map[key]bool{},
		source: map[key]bool{}, records: map[key]*record{},
	}
	for i := range r.idle {
		r.idle[i] = true
	}
	tenant := r.tenants()
	accounts := make([][]int, len(r.queues))
	for _, e := range events {
		k := key{tenant[e.Tenant], e.Account}
		if e.Kind != "aggregate" && r.records[k] == nil {
			// Before its first request a leaver's account is on and a joiner's is off.
			on := e.Kind == "leaver"
			r.source[k], r.records[k] = on, &record{active: on, changed: -1}
			accounts[k.tenant] = append(accounts[k.tenant], e.Account)
		}
	}
	for _, list := range accounts {
		sort.Ints(list)
	}
	r.named = accounts

	next, seq := 0, 0
	for next < len(events) || len(r.running) > 0 || len(r.retries) > 0 {
		now := r.nextTime(next)
		for len(r.running) > 0 && r.running[0].at == now {
			r.finish(heap.Pop(&r.running).(*task), now)
		}
		for len(r.retries) > 0 && r.retries[0].at == now {
			t := heap.Pop(&r.retries).(*task)
			q := r.queues[t.tenant]
			q.people = append([]*task{t}, q.people...)
		}
		for ; next < len(events) && events[next].At == now; next++ {
			e := events[next]
			ten := tenant[e.Tenant]
			q := r.queues[ten]
			if e.Kind != "aggregate" {
				r.out.People = append(r.out.People, Person{Tenant: e.Tenant, Kind: e.Kind, Account: e.Account, Asked: now})
				r.fails = append(r.fails, e.Fails)
				q.people = append(q.people, &task{seq: seq, tenant: ten, person: len(r.out.People) - 1})
				seq++
				continue
			}
			n := pagesOf(e)
			seen := map[int]bool{}
			for _, a := range accounts[ten] {
				if a <= e.Accounts {
					seen[a] = r.source[key{ten, a}]
				}
			}
			r.seen = append(r.seen, seen)
			r.left = append(r.left, n)
			r.out.Jobs = append(r.out.Jobs, Job{Tenant: e.Tenant, Accounts: e.Accounts, Pages: n, Asked: now, Started: -1})
			for i := range n {
				q.pages = append(q.pages, &task{seq: seq, tenant: ten, person: -1, job: len(r.out.Jobs) - 1, page: i + 1})
				seq++
			}
		}
		r.dispatch(now)
	}
	return r.out
}

func (r *replay) tenants() map[string]int {
	ids := map[string]int{}
	only := map[string]bool{}
	for _, t := range r.p.OnlyTenants {
		only[t] = true
	}
	for _, e := range r.events {
		if _, ok := ids[e.Tenant]; !ok {
			ids[e.Tenant] = len(ids)
			r.queues = append(r.queues, &queue{lane: r.p.PeopleFirst && (r.p.OnlyTenants == nil || only[e.Tenant])})
		}
	}
	return ids
}

func (r *replay) nextTime(next int) int {
	now := -1
	for _, at := range []int{first(r.running), first(r.retries)} {
		if at >= 0 && (now < 0 || at < now) {
			now = at
		}
	}
	if next < len(r.events) && (now < 0 || r.events[next].At < now) {
		now = r.events[next].At
	}
	return now
}

func first(h byTime) int {
	if len(h) == 0 {
		return -1
	}
	return h[0].at
}

func (r *replay) dispatch(now int) {
	for w := range r.idle {
		if !r.idle[w] {
			continue
		}
		t := r.pick(w >= r.p.Workers-r.p.Reserved)
		if t == nil {
			continue
		}
		seconds := PersonSeconds
		if t.person >= 0 {
			p := &r.out.People[t.person]
			r.locked[key{t.tenant, p.Account}] = true
			t.attempt++
		} else {
			seconds = PageSeconds
			r.queues[t.tenant].busy++
			if j := &r.out.Jobs[t.job]; j.Started < 0 {
				j.Started = now
			}
		}
		r.turn++
		r.queues[t.tenant].served = r.turn
		r.idle[w] = false
		r.out.Busy += seconds
		t.worker, t.at = w, now+seconds
		heap.Push(&r.running, t)
	}
}

// pick takes the next task for one idle worker out of the queues.
func (r *replay) pick(peopleOnly bool) *task {
	type choice struct {
		q      *queue
		person int // place in q.people, -1 for the first page
		rank   [4]int
	}
	var best *choice
	offer := func(c choice) {
		if best == nil || less(c.rank, best.rank) {
			best = &c
		}
	}
	for _, q := range r.queues {
		person := r.firstFree(q)
		page := len(q.pages) > 0 && !peopleOnly && (r.p.TenantCap == 0 || q.busy < r.p.TenantCap)
		ahead := q.lane || peopleOnly
		// Without the lane a person waits behind the pages of the same tenant that were asked for earlier.
		if person >= 0 && !ahead && len(q.pages) > 0 && q.pages[0].seq < q.people[person].seq {
			person = -1
		}
		rank := func(class, seq int) [4]int {
			if r.p.FairTurns {
				return [4]int{class, q.busy, q.served, seq}
			}
			return [4]int{class, seq}
		}
		switch {
		case person >= 0 && ahead:
			offer(choice{q, person, rank(0, q.people[person].seq)})
		case person >= 0:
			offer(choice{q, person, rank(1, q.people[person].seq)})
		case page:
			offer(choice{q, -1, rank(1, q.pages[0].seq)})
		}
	}
	if best == nil {
		return nil
	}
	if best.person < 0 {
		t := best.q.pages[0]
		best.q.pages = best.q.pages[1:]
		return t
	}
	t := best.q.people[best.person]
	best.q.people = append(best.q.people[:best.person:best.person], best.q.people[best.person+1:]...)
	return t
}

func less(a, b [4]int) bool {
	for i := range a {
		if a[i] != b[i] {
			return a[i] < b[i]
		}
	}
	return false
}

func (r *replay) firstFree(q *queue) int {
	for i, t := range q.people {
		if t.attempt > 0 || !r.locked[key{t.tenant, r.out.People[t.person].Account}] {
			return i
		}
	}
	return -1
}

func (r *replay) finish(t *task, now int) {
	r.idle[t.worker] = true
	r.out.End = max(r.out.End, now)
	if t.person < 0 {
		r.queues[t.tenant].busy--
		r.write(t, now)
		if r.left[t.job]--; r.left[t.job] == 0 {
			r.out.Jobs[t.job].Done = now
		}
		return
	}
	p := &r.out.People[t.person]
	p.Attempts = t.attempt
	if t.attempt <= r.fails[t.person] {
		// The account stays locked, so a later request for it cannot overtake the retry.
		t.at = now + RetrySeconds<<(t.attempt-1)
		heap.Push(&r.retries, t)
		return
	}
	k := key{t.tenant, p.Account}
	delete(r.locked, k)
	on := p.Kind == "joiner"
	p.Done = now
	r.source[k] = on
	*r.records[k] = record{active: on, changed: now, last: t.person}
	for j, job := range r.out.Jobs {
		if job.Tenant == p.Tenant && p.Account <= job.Accounts && r.waiting(j, p.Account) {
			p.Raced = true
		}
	}
}

// waiting says whether the page of a job that holds this account is still to be written.
func (r *replay) waiting(job, account int) bool {
	_, ok := r.seen[job][account]
	return ok
}

func (r *replay) write(t *task, now int) {
	job := r.out.Jobs[t.job]
	seen := r.seen[t.job]
	named := r.named[t.tenant]
	for _, a := range named[sort.SearchInts(named, (t.page-1)*PageSize+1):] {
		if a > t.page*PageSize || a > job.Accounts {
			break
		}
		was := seen[a]
		delete(seen, a)
		rec := r.records[key{t.tenant, a}]
		if rec.active == was {
			continue
		}
		if r.p.Guard && (r.p.GuardedWorkers == 0 || t.worker < r.p.GuardedWorkers) && rec.changed >= job.Asked {
			r.out.Guarded++
			continue
		}
		rec.active = was
		if rec.changed >= job.Asked {
			p := &r.out.People[rec.last]
			if p.Undone == nil {
				p.Undone = &Undone{Read: job.Asked, Page: t.page, Pages: job.Pages, Written: now}
			}
		}
	}
}
