package posdesk

import (
	"fmt"
	"sort"
	"sync"
	"time"
)

type Job struct {
	Page     Page
	Attempts int
	Replay   bool
	Added    int
}

type Engine struct {
	mu       sync.Mutex
	adapters map[string]Adapter
	lenient  map[string]bool
	store    map[string]Sale
	issues   []Issue
	dlq      []*Job
	events   []Event
	stat     map[string]*provStat
	queue    chan *Job
	pending  int
	retries  int
	now      func() time.Time
}

type provStat struct {
	ok, held, dead int
	groups         map[string]bool
	replays        int
	replayDirty    bool
}

func New(workers int) *Engine {
	e := &Engine{queue: make(chan *Job, 4096), now: time.Now}
	e.reset()
	for i := 0; i < workers; i++ {
		go func() {
			for j := range e.queue {
				e.process(j)
			}
		}()
	}
	return e
}

func (e *Engine) reset() {
	e.adapters = map[string]Adapter{"ringside": ringside(), "tabline": tabline()}
	e.lenient = map[string]bool{}
	e.store = map[string]Sale{}
	e.issues, e.dlq, e.events = nil, nil, nil
	e.stat = map[string]*provStat{}
	e.retries = 0
}

func (e *Engine) Reset() {
	e.mu.Lock()
	defer e.mu.Unlock()
	e.reset()
	e.log("reset", "fresh state, two POS adapters registered")
}

func (e *Engine) log(kind, msg string) {
	e.events = append(e.events, Event{At: e.now().UTC().Format("15:04:05.000"), Kind: kind, Msg: msg})
	if len(e.events) > 80 {
		e.events = e.events[len(e.events)-80:]
	}
}

func (e *Engine) st(p string) *provStat {
	s := e.stat[p]
	if s == nil {
		s = &provStat{groups: map[string]bool{}}
		e.stat[p] = s
	}
	return s
}

func (e *Engine) AddSource() bool {
	e.mu.Lock()
	defer e.mu.Unlock()
	if _, ok := e.adapters["invoices"]; ok {
		return false
	}
	e.adapters["invoices"] = invoices()
	e.log("source", "registered adapter 'invoices' (purchase source); same queue, same checks, no pipeline change")
	return true
}

func (e *Engine) Sync(group string, replay bool) (int, error) {
	var g *Group
	for i := range Groups {
		if Groups[i].Name == group {
			g = &Groups[i]
		}
	}
	if g == nil {
		return 0, fmt.Errorf("unknown group %q", group)
	}
	n := 0
	e.mu.Lock()
	for _, p := range GenPages(*g) {
		if _, ok := e.adapters[p.Provider]; !ok {
			e.log("skip", fmt.Sprintf("%s / %s: no adapter for source '%s' yet", g.Name, p.Venue, p.Provider))
			continue
		}
		if p.Seq == 1 {
			e.st(p.Provider).groups[g.Name] = true
			if replay {
				e.st(p.Provider).replays++
			}
		}
		e.pending++
		n++
		e.queue <- &Job{Page: p, Replay: replay}
	}
	e.log("enqueue", fmt.Sprintf("%s: %d page jobs queued%s", g.Name, n, map[bool]string{true: " (replay)", false: ""}[replay]))
	e.mu.Unlock()
	return n, nil
}

func (e *Engine) retry(j *Job, why string) {
	e.retries++
	d := time.Duration(j.Attempts) * 150 * time.Millisecond
	e.log("retry", fmt.Sprintf("%s p%d attempt %d failed (%s); retry in %dms", j.Page.Venue, j.Page.Seq, j.Attempts, why, d.Milliseconds()))
	time.AfterFunc(d, func() { e.queue <- j })
}

func (e *Engine) process(j *Job) {
	e.mu.Lock()
	ad := e.adapters[j.Page.Provider]
	lenient := e.lenient[j.Page.Provider]
	j.Attempts++
	if j.Page.Flaky && j.Attempts == 1 {
		e.retry(j, "provider returned 503")
		e.mu.Unlock()
		return
	}
	e.mu.Unlock()

	var sales []Sale
	var reported int
	var err error
	if ad.Parse == nil {
		err = fmt.Errorf("no adapter for %s", j.Page.Provider)
	} else {
		sales, reported, err = ad.Parse(j.Page.Body, lenient)
	}

	e.mu.Lock()
	defer e.mu.Unlock()
	pg, s := j.Page, e.st(j.Page.Provider)
	if err != nil {
		if j.Attempts < 3 {
			e.retry(j, err.Error())
			return
		}
		s.dead++
		e.dlq = append(e.dlq, j)
		e.pending--
		e.log("dlq", fmt.Sprintf("%s p%d moved to dead-letter after %d attempts: %v", pg.Venue, pg.Seq, j.Attempts, err))
		return
	}
	sum := 0
	for _, x := range sales {
		sum += x.Cents
	}
	if sum != reported {
		if !j.Replay {
			s.held++
		}
		e.pending--
		if !j.Replay {
			e.issues = append(e.issues, Issue{"total-mismatch", pg.Provider, pg.Group, pg.Venue, fmt.Sprintf("page %d", pg.Seq),
				fmt.Sprintf("rows sum to %s but provider reports %s; whole page held back", Dollars(sum), Dollars(reported))})
		}
		e.log("hold", fmt.Sprintf("%s p%d held: totals differ by %s", pg.Venue, pg.Seq, Dollars(reported-sum)))
		return
	}
	acc, bad, dup := 0, 0, 0
	for _, x := range sales {
		x.Provider, x.Group, x.Venue = pg.Provider, pg.Group, pg.Venue
		if rule, detail := Check(x, e.now()); rule != "" {
			bad++
			if !j.Replay {
				e.issues = append(e.issues, Issue{rule, pg.Provider, pg.Group, pg.Venue, x.ID, detail})
			}
			continue
		}
		if _, ok := e.store[x.ID]; ok {
			dup++
			continue
		}
		e.store[x.ID] = x
		acc++
	}
	if len(e.issues) > 300 {
		e.issues = e.issues[len(e.issues)-300:]
	}
	s.ok++
	e.pending--
	if j.Replay && acc > 0 {
		s.replayDirty = true
	}
	e.log("done", fmt.Sprintf("%s p%d: %d stored, %d quarantined, %d already seen", pg.Venue, pg.Seq, acc, bad, dup))
}

func (e *Engine) Fit(provider string) (int, error) {
	e.mu.Lock()
	if _, ok := e.adapters[provider]; !ok {
		e.mu.Unlock()
		return 0, fmt.Errorf("unknown provider %q", provider)
	}
	e.lenient[provider] = true
	var redrive []*Job
	var keep []*Job
	for _, j := range e.dlq {
		if j.Page.Provider == provider {
			redrive = append(redrive, j)
		} else {
			keep = append(keep, j)
		}
	}
	e.dlq = keep
	e.st(provider).dead -= len(redrive)
	e.log("fit", fmt.Sprintf("%s adapter now accepts '$'-prefixed money; redriving %d dead-letter pages", provider, len(redrive)))
	for _, j := range redrive {
		j.Attempts = 0
		e.pending++
		e.queue <- j
	}
	e.mu.Unlock()
	return len(redrive), nil
}

type Proof struct {
	Provider  string   `json:"provider"`
	Kind      string   `json:"kind"`
	Pages     int      `json:"pages"`
	Groups    []string `json:"groups"`
	Criteria  []Crit   `json:"criteria"`
	Proven    bool     `json:"proven"`
	Held      int      `json:"held"`
	Dead      int      `json:"dead"`
	Rows      int      `json:"rows"`
	Cents     int      `json:"cents"`
	Violation int      `json:"violations"`
}

type Crit struct {
	Name string `json:"name"`
	OK   bool   `json:"ok"`
	Note string `json:"note"`
}

type Digest struct {
	Group  string `json:"group"`
	Venue  string `json:"venue"`
	Text   string `json:"text"`
	Cents  int    `json:"cents"`
	Held   int    `json:"held"`
	Source string `json:"source"`
}

type State struct {
	Groups   []Group  `json:"groups"`
	Proofs   []Proof  `json:"proofs"`
	Issues   []Issue  `json:"issues"`
	Events   []Event  `json:"events"`
	Digests  []Digest `json:"digests"`
	Pending  int      `json:"pending"`
	Retries  int      `json:"retries"`
	Stored   int      `json:"stored"`
	Dead     int      `json:"dead"`
	Sources  []string `json:"sources"`
	Quarant  int      `json:"quarantined"`
	Registry []string `json:"registry"`
}

func (e *Engine) State() State {
	e.mu.Lock()
	defer e.mu.Unlock()
	st := State{Groups: Groups, Pending: e.pending, Retries: e.retries, Stored: len(e.store), Dead: len(e.dlq)}
	st.Issues = append([]Issue{}, e.issues...)
	for i, j := 0, len(st.Issues)-1; i < j; i, j = i+1, j-1 {
		st.Issues[i], st.Issues[j] = st.Issues[j], st.Issues[i]
	}
	if len(st.Issues) > 40 {
		st.Issues = st.Issues[:40]
	}
	st.Quarant = len(e.issues)
	st.Events = append([]Event{}, e.events...)
	for i, j := 0, len(st.Events)-1; i < j; i, j = i+1, j-1 {
		st.Events[i], st.Events[j] = st.Events[j], st.Events[i]
	}
	for _, p := range []string{"ringside", "tabline", "invoices"} {
		ad, ok := e.adapters[p]
		if !ok {
			continue
		}
		st.Registry = append(st.Registry, p)
		s := e.st(p)
		pr := Proof{Provider: p, Kind: ad.Kind, Pages: s.ok + s.held + s.dead, Held: s.held, Dead: len(e.dlqFor(p))}
		for g := range s.groups {
			pr.Groups = append(pr.Groups, g)
		}
		sort.Strings(pr.Groups)
		for _, x := range e.store {
			if x.Provider != p {
				continue
			}
			pr.Rows++
			pr.Cents += x.Cents
			if rule, _ := Check(x, e.now()); rule != "" {
				pr.Violation++
			}
		}
		pr.Criteria = []Crit{
			{"Fits two real customer groups", len(pr.Groups) >= 2, fmt.Sprintf("%d group(s) synced", len(pr.Groups))},
			{"No page stuck in dead-letter", pr.Pages > 0 && pr.Dead == 0, fmt.Sprintf("%d stuck", pr.Dead)},
			{"Replay adds zero duplicates", s.replays > 0 && !s.replayDirty, fmt.Sprintf("%d replay run(s)", s.replays)},
			{"Nothing bad reached the store", pr.Rows > 0 && pr.Violation == 0, fmt.Sprintf("%d violating rows of %d", pr.Violation, pr.Rows)},
		}
		pr.Proven = true
		for _, c := range pr.Criteria {
			pr.Proven = pr.Proven && c.OK
		}
		st.Proofs = append(st.Proofs, pr)
	}
	type key struct{ g, v string }
	rev := map[key]int{}
	units := map[key]map[string]int{}
	src := map[key]string{}
	for _, x := range e.store {
		if x.Kind != "sale" {
			continue
		}
		k := key{x.Group, x.Venue}
		rev[k] += x.Cents
		if units[k] == nil {
			units[k] = map[string]int{}
		}
		units[k][x.Item] += x.Qty
		src[k] = x.Provider
	}
	held := map[key]int{}
	for _, is := range e.issues {
		held[key{is.Group, is.Venue}]++
	}
	var keys []key
	for k := range rev {
		keys = append(keys, k)
	}
	sort.Slice(keys, func(a, b int) bool {
		if keys[a].g != keys[b].g {
			return keys[a].g < keys[b].g
		}
		return keys[a].v < keys[b].v
	})
	for _, k := range keys {
		top, tn := "", 0
		for it, n := range units[k] {
			if n > tn || (n == tn && it < top) {
				top, tn = it, n
			}
		}
		st.Digests = append(st.Digests, Digest{k.g, k.v, fmt.Sprintf("%s sold %s; top pour %s (%d). %d row(s) held for review and left out.", k.v, Dollars(rev[k]), top, tn, held[k]), rev[k], held[k], src[k]})
	}
	return st
}

func (e *Engine) dlqFor(p string) []*Job {
	var out []*Job
	for _, j := range e.dlq {
		if j.Page.Provider == p {
			out = append(out, j)
		}
	}
	return out
}
