package main

import (
	"errors"
	"fmt"
	"sort"
	"strings"
	"sync"
)

const (
	breakerAfter = 2
	retries      = 2
	maxLog       = 40
)

var errSourceDown = errors.New("source timed out")

type Source struct {
	SourceSpec `json:"-"`
	ID         string `json:"id"`
	Name       string `json:"name"`
	CentsACall int    `json:"centsPerCall"`
	Published  int    `json:"published"`
	Cursor     int    `json:"checkpoint"`
	Down       bool   `json:"down"`
	Failures   int    `json:"failedCycles"`
	Calls      int    `json:"calls"`
	Errors     int    `json:"errors"`
	SpentCents int    `json:"spentCents"`
	Stored     int    `json:"stored"`
	Duplicates int    `json:"duplicates"`
	Status     string `json:"status"`
	Waiting    int    `json:"waiting"`
	Threats    int    `json:"threats"`
}

type Sighting struct {
	Source string `json:"source"`
	Seq    int    `json:"seq"`
	Seen   string `json:"seenAs"`
}

type Case struct {
	Key       string     `json:"key"`
	Kind      string     `json:"kind"`
	Score     int        `json:"score"`
	Signals   []Signal   `json:"signals"`
	State     string     `json:"state"`
	FirstFrom string     `json:"firstFrom"`
	Sightings []Sighting `json:"sightings"`
	Report    string     `json:"report,omitempty"`
	age       int
	features  map[string]bool
}

type Rejected struct {
	Source string `json:"source"`
	Seq    int    `json:"seq"`
	Target string `json:"target"`
	Reason string `json:"reason"`
}

type Pipeline struct {
	mu          sync.Mutex
	cycle       int
	budgetCents int
	sources     []*Source
	cases       map[string]*Case
	rejected    []Rejected
	log         []string
}

func NewPipeline() *Pipeline {
	p := &Pipeline{}
	p.reset()
	return p
}

func (p *Pipeline) reset() {
	p.cycle, p.budgetCents, p.rejected, p.log = 0, 200, nil, nil
	p.cases = map[string]*Case{}
	p.sources = nil
	for _, s := range sourceSpecs {
		p.sources = append(p.sources, &Source{SourceSpec: s, ID: s.ID, Name: s.Name, CentsACall: s.CentsACall, Status: "not run"})
	}
	p.runCycle()
}

func (p *Pipeline) Reset() {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.reset()
}

func (p *Pipeline) logf(format string, a ...any) {
	p.log = append([]string{fmt.Sprintf("Cycle %d: ", p.cycle) + fmt.Sprintf(format, a...)}, p.log...)
	if len(p.log) > maxLog {
		p.log = p.log[:maxLog]
	}
}

// fetch reads one page after the checkpoint. It does not move the checkpoint.
func fetch(s Source, from int) ([]Record, error) {
	if s.Down {
		return nil, errSourceDown
	}
	var page []Record
	for seq := from; seq < s.Published && len(page) < s.PageSize; seq++ {
		page = append(page, publish(s.ID, seq))
	}
	return page, nil
}

// priority orders sources by confirmed threats per cent spent, so a tight budget goes where it
// finds the most. A source never tried comes first.
func priority(s *Source) float64 {
	if s.SpentCents == 0 {
		return 1e9
	}
	return float64(s.Threats) / float64(s.SpentCents)
}

func (p *Pipeline) RunCycle() {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.runCycle()
}

func (p *Pipeline) runCycle() {
	p.cycle++
	for _, s := range p.sources {
		s.Published += s.PerCycle
	}
	p.countThreats()
	order := append([]*Source(nil), p.sources...)
	sort.SliceStable(order, func(i, j int) bool { return priority(order[i]) > priority(order[j]) })

	left := p.budgetCents
	planned := map[*Source]int{}
	probing := map[*Source]bool{}
	// Each source gets one page before any source gets a second one.
	for round, more := 0, true; more; round++ {
		more = false
		for _, s := range order {
			pages := (s.Published - s.Cursor + s.PageSize - 1) / s.PageSize
			if s.Failures >= breakerAfter {
				pages = 1
				probing[s] = true
			}
			if round >= pages {
				continue
			}
			if left < s.CentsACall {
				continue
			}
			left -= s.CentsACall
			planned[s]++
			more = true
		}
	}

	type result struct {
		records             []Record
		calls, errors       int
		ok, failed, skipped bool
	}
	results := make([]result, len(order))
	var wg sync.WaitGroup
	for i, s := range order {
		if planned[s] == 0 {
			results[i].skipped = true
			continue
		}
		wg.Add(1)
		go func(i int, s Source, pages int) {
			defer wg.Done()
			r := &results[i]
			from := s.Cursor
			for n := 0; n < pages; n++ {
				page, err := fetch(s, from)
				r.calls++
				if err != nil {
					r.errors++
					r.failed = true
					return
				}
				r.records = append(r.records, page...)
				from += len(page)
				r.ok = true
			}
		}(i, *s, planned[s])
	}
	wg.Wait()

	for i, s := range order {
		r := &results[i]
		if r.skipped {
			s.Status = "skipped: over budget"
			p.logf("%s skipped, the budget is spent. %d records wait at the checkpoint.", s.Name, s.Published-s.Cursor)
			continue
		}
		if r.failed && !probing[s] {
			// The retries are billed too; a source with an open breaker gets one probe only.
			for n := 0; n < retries && left >= s.CentsACall; n++ {
				left -= s.CentsACall
				r.calls++
				r.errors++
			}
		}
		s.Calls += r.calls
		s.Errors += r.errors
		s.SpentCents += r.calls * s.CentsACall
		if r.failed {
			s.Failures++
			s.Status = "failing"
			if s.Failures >= breakerAfter {
				s.Status = "paused: one probe a cycle"
			}
			p.logf("%s timed out (%d calls). Checkpoint stays at %d, nothing is lost.", s.Name, r.calls, s.Cursor)
			continue
		}
		recovered := s.Failures > 0
		s.Failures = 0
		for _, rec := range r.records {
			p.ingest(s, rec)
		}
		// The checkpoint moves only after the records are stored.
		s.Cursor += len(r.records)
		s.Status = "healthy"
		if s.Cursor < s.Published {
			s.Status = "behind"
		}
		if recovered {
			p.logf("%s is back. Read %d records from the checkpoint; repeats were dropped.", s.Name, len(r.records))
		}
	}
	p.countThreats()
}

func (p *Pipeline) ingest(s *Source, r Record) {
	key, err := canonical(r.Kind, r.Target)
	if err != nil {
		p.rejected = append(p.rejected, Rejected{r.Source, r.Seq, r.Target, err.Error()})
		if len(p.rejected) > maxLog {
			p.rejected = p.rejected[len(p.rejected)-maxLog:]
		}
		return
	}
	c, seen := p.cases[key]
	if !seen {
		c = &Case{Key: key, Kind: r.Kind, FirstFrom: r.Source, age: r.AgeDays, features: map[string]bool{}}
		p.cases[key] = c
		s.Stored++
	} else {
		s.Duplicates++
		for _, o := range c.Sightings {
			if o.Source == r.Source {
				return
			}
		}
	}
	c.Sightings = append(c.Sightings, Sighting{r.Source, r.Seq, r.Target})
	for _, f := range r.Features {
		c.features[f] = true
	}
	c.Score, c.Signals = score(key, c.age, c.features)
	if c.State == "takedown drafted" || c.State == "dismissed" {
		return
	}
	switch {
	case c.Score >= confirmScore:
		c.State = "needs approval"
	case c.Score >= reviewScore:
		c.State = "needs review"
	default:
		c.State = "ignored"
	}
}

func (p *Pipeline) countThreats() {
	n := map[string]int{}
	for _, c := range p.cases {
		if c.Score >= confirmScore && c.State != "dismissed" {
			n[c.FirstFrom]++
		}
	}
	for _, s := range p.sources {
		s.Threats = n[s.ID]
		s.Waiting = s.Published - s.Cursor
	}
}

var errNotFound = errors.New("not found")

func (p *Pipeline) SetDown(id string, down bool) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	for _, s := range p.sources {
		if s.ID == id {
			s.Down = down
			return nil
		}
	}
	return errNotFound
}

func (p *Pipeline) SetBudget(cents int) error {
	if cents < 0 || cents > 100000 {
		return errors.New("budget must be between $0 and $1000")
	}
	p.mu.Lock()
	defer p.mu.Unlock()
	p.budgetCents = cents
	return nil
}

func (p *Pipeline) Decide(key, action string) error {
	p.mu.Lock()
	defer p.mu.Unlock()
	c, ok := p.cases[key]
	if !ok {
		return errNotFound
	}
	if c.State != "needs approval" && c.State != "needs review" {
		return fmt.Errorf("this case is already %q", c.State)
	}
	switch action {
	case "approve":
		c.State = "takedown drafted"
		c.Report = report(c)
		p.logf("Takedown report drafted for %s. Nothing is sent.", c.Key)
	case "dismiss":
		c.State = "dismissed"
		p.logf("%s marked not a threat. New sightings will not reopen it.", c.Key)
	default:
		return errors.New("action must be approve or dismiss")
	}
	p.countThreats()
	return nil
}

func report(c *Case) string {
	to := map[string]string{"domain": "the domain registrar and host", "account": "the social platform", "app": "the app store"}[c.Kind]
	var b strings.Builder
	fmt.Fprintf(&b, "To: abuse team at %s\nSubject: Impersonation of %s: %s\n\nPlease remove this %s. It impersonates %s.\n\nEvidence:\n", to, brandName, c.Key, c.Kind, brandName)
	for _, s := range c.Signals {
		fmt.Fprintf(&b, "- %s\n", s.Text)
	}
	b.WriteString("\nSeen by:\n")
	for _, s := range c.Sightings {
		fmt.Fprintf(&b, "- %s, record %d, as %q\n", s.Source, s.Seq, s.Seen)
	}
	return b.String()
}

type State struct {
	Brand       string     `json:"brand"`
	Cycle       int        `json:"cycle"`
	BudgetCents int        `json:"budgetCents"`
	Sources     []Source   `json:"sources"`
	Cases       []Case     `json:"cases"`
	Ignored     int        `json:"ignored"`
	Rejected    []Rejected `json:"rejected"`
	Log         []string   `json:"log"`
}

func (p *Pipeline) State() State {
	p.mu.Lock()
	defer p.mu.Unlock()
	st := State{Brand: brandName, Cycle: p.cycle, BudgetCents: p.budgetCents, Cases: []Case{},
		Rejected: append([]Rejected{}, p.rejected...), Log: append([]string{}, p.log...)}
	for _, s := range p.sources {
		st.Sources = append(st.Sources, *s)
	}
	for _, c := range p.cases {
		if c.State == "ignored" {
			st.Ignored++
			continue
		}
		cp := *c
		cp.Sightings = append([]Sighting{}, c.Sightings...)
		st.Cases = append(st.Cases, cp)
	}
	rank := map[string]int{"needs approval": 0, "needs review": 1, "takedown drafted": 2, "dismissed": 3}
	sort.Slice(st.Cases, func(i, j int) bool {
		a, b := st.Cases[i], st.Cases[j]
		if rank[a.State] != rank[b.State] {
			return rank[a.State] < rank[b.State]
		}
		if a.Score != b.Score {
			return a.Score > b.Score
		}
		return a.Key < b.Key
	})
	return st
}
