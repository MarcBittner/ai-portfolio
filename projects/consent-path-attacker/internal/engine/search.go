package engine

import (
	"context"
	"errors"
	"fmt"
	"maps"
	"math/rand/v2"
	"slices"
	"sort"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"consentpath/internal/rules"
)

type pair struct{ call, who string }

type node struct {
	steps  []Step
	state  string
	kinds  string
	counts map[string]int
	rank   int
}

type race struct {
	prefix []Step
	a, b   Step
	rule   string // the rule that asked for this pair, or ""
	names  string
}

// Rate is what happened when two calls were sent at the same moment many times.
type Rate struct {
	Calls string `json:"calls"`
	Rule  string `json:"rule,omitempty"`
	Broke int    `json:"broke"`
	Tries int    `json:"tries"`
}

type Unproved struct {
	Rule string `json:"rule"`
	Text string `json:"text"`
	Why  string `json:"why"`
}

type search struct {
	*Engine
	ctx     context.Context
	started time.Time
	half    func() bool                 // half of the budget is used
	report  func(kind string, data any) // must be done with data when it returns

	mu        sync.Mutex
	states    map[string]bool
	kindsSeen map[string]int
	levels    [][]*node // states still to look at, by length
	tried     map[pair]int
	accepted  map[pair]bool
	refused   map[pair]int
	idle      map[pair]bool // accepted, touched nobody and changed nothing
	races     []*race
	raceSeen  map[string]bool
	probed    map[string]bool
	rates     []Rate
	findings  []*Finding
	unproved  []Unproved
	proving   map[string]*sync.Mutex
	pending   map[string]bool
	hinted    []string // rules that a suggested sequence broke
	walked    bool     // the breadth first part is done

	sequences atomic.Int64
	depth     atomic.Int64
	proofs    sync.WaitGroup
}

func (e *Engine) newSearch(ctx context.Context, report func(string, any)) *search {
	return &search{
		Engine: e, ctx: ctx, started: time.Now(), report: report,
		states: map[string]bool{}, kindsSeen: map[string]int{}, tried: map[pair]int{}, accepted: map[pair]bool{},
		refused: map[pair]int{}, idle: map[pair]bool{}, raceSeen: map[string]bool{}, probed: map[string]bool{}, proving: map[string]*sync.Mutex{}, pending: map[string]bool{},
	}
}

// worth drops a person for a call once the service has three times said "I do not know you"
// and never anything else: the answer 401 does not depend on the state of a session.
func (s *search) worth(call, who string) bool {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := pair{call, who}
	return !(s.refused[p] >= 3 && s.refused[p] == s.tried[p]) && !s.idle[p]
}

func (s *search) note(st Step, status int, ok bool) {
	s.mu.Lock()
	defer s.mu.Unlock()
	p := pair{st.Call, st.Who}
	s.tried[p]++
	if status == 401 {
		s.refused[p]++
	}
	if ok {
		s.accepted[p] = true
	}
}

// run searches breadth first until every state up to the longest length was seen or the time is up.
// Races that a rule asks for run beside it in one worker. The other pairs join after half of the budget.
func (s *search) run(hints [][]rules.EverydayStep) (complete bool) {
	stop := make(chan struct{})
	var racer sync.WaitGroup
	racer.Add(1)
	go func() {
		defer racer.Done()
		for {
			if s.raceOnce() {
				continue
			}
			select {
			case <-stop:
				return
			case <-s.ctx.Done():
				return
			case <-time.After(5 * time.Millisecond):
			}
		}
	}()
	for _, q := range hints {
		s.tryHint(q)
	}
	s.levels = make([][]*node, s.MaxLen+1)
	s.levels[0] = []*node{{counts: map[string]int{}}}
	for depth := 0; depth < s.MaxLen && s.ctx.Err() == nil; depth++ {
		s.depth.Store(int64(depth + 1))
		s.mu.Lock()
		level := s.levels[depth]
		s.order(level)
		s.mu.Unlock()
		s.each(len(level), func(i int) {
			for _, close := range s.expand(level[i], nil) {
				later := s.expand(close, nil)
				s.mu.Lock()
				s.levels[depth+2] = append(s.levels[depth+2], later...)
				s.mu.Unlock()
			}
		})
	}
	close(stop)
	s.mu.Lock()
	s.walked = true
	s.mu.Unlock()
	s.each(s.Workers, func(int) {
		for s.raceOnce() {
		}
	})
	racer.Wait()
	s.proofs.Wait()
	return s.ctx.Err() == nil
}

// order decides which states of one length go first: those where more of the events named in the
// rules have happened, because only there can a rule break, or where a copy is held; then the rarer ones.
func (s *search) order(level []*node) {
	named := map[string]bool{}
	for _, r := range s.Rules.Rules {
		named[r.Event] = true
		for _, ev := range []*rules.Event{r.When, r.Needs, r.Unless, r.After, r.Never, r.RecordedBy} {
			if ev != nil {
				named[ev.Type] = true
			}
		}
	}
	for _, n := range level {
		for k := range strings.FieldsSeq(n.kinds) {
			if named[k] {
				n.rank++
			}
		}
	}
	sort.SliceStable(level, func(a, b int) bool {
		if x, y := level[a].rank, level[b].rank; x != y {
			return x > y
		}
		return s.kindsSeen[level[a].kinds] < s.kindsSeen[level[b].kinds]
	})
}

func (s *search) each(n int, f func(int)) {
	var wg sync.WaitGroup
	var at atomic.Int64
	for range min(n, s.Workers) {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for s.ctx.Err() == nil {
				i := int(at.Add(1)) - 1
				if i >= n {
					return
				}
				f(i)
			}
		}()
	}
	wg.Wait()
}

func (s *search) rebuild(n *node) *world {
	w := s.newWorld()
	for _, st := range n.steps {
		r, err := w.run(s.ctx, st)
		if err != nil || !r.ex.ok() {
			return nil
		}
	}
	return w
}

type done struct {
	step  Step
	made  map[string]int // event types this call added
	reach uint
}

// expand tries every next call from one state. A refused call leaves the state alone, so the same
// world is used for the next call; after an accepted call that changed something it is built again.
//
// It returns the new states where the very next call decides, because two children have not met yet.
// The search looks at those at once, one call ahead of the rest. Where a caller holds something old,
// such as a tag from before a change, it tries at once only the calls that use it.
func (s *search) expand(n *node, only func(Step) bool) (close []*node) {
	w := s.rebuild(n)
	if w == nil {
		return nil
	}
	todo := w.candidates(s.worth)
	if only != nil {
		todo = slices.DeleteFunc(todo, func(st Step) bool { return !only(st) })
	}
	s.mu.Lock()
	sort.SliceStable(todo, func(a, b int) bool {
		return s.tried[pair{todo[a].Call, todo[a].Who}] < s.tried[pair{todo[b].Call, todo[b].Who}]
	})
	s.mu.Unlock()
	var good []done
	var probes []*node
	defer func() {
		for _, p := range probes {
			s.expand(p, reusesOld)
		}
	}()
	for _, st := range todo {
		if s.ctx.Err() != nil {
			return close
		}
		if st.Again == nil && !s.worth(st.Call, st.Who) {
			continue
		}
		if w == nil {
			if w = s.rebuild(n); w == nil {
				return close
			}
		}
		r, err := w.run(s.ctx, st)
		if err != nil {
			w = nil
			continue
		}
		s.sequences.Add(1)
		s.note(st, r.ex.Status, r.ex.ok())
		if !r.ex.ok() {
			if r.ex.Status >= 500 {
				w = nil
			}
			continue
		}
		v, err := w.judge(s.ctx)
		if err != nil {
			w = nil
			continue
		}
		path := append(cloneSteps(n.steps), cloneStep(st))
		if len(v.violations) > 0 {
			s.suspect(Sequence{Steps: path}, w.sequence(), v.violations, st.Call)
			w = nil
			continue
		}
		made := map[string]int{}
		for k, c := range v.counts {
			if c > n.counts[k] && !strings.HasSuffix(k, ".read") {
				made[k] = c - n.counts[k]
			}
		}
		if method := s.Doc.Op(st.Call).Method; method != "GET" {
			good = append(good, done{st, made, r.touches})
		}
		if v.state == n.state {
			if r.touches == 0 {
				s.mu.Lock()
				s.idle[pair{st.Call, st.Who}] = true
				s.mu.Unlock()
			}
			continue
		}
		met := w.mixed
		w = nil
		s.mu.Lock()
		if !s.states[v.state] {
			s.states[v.state] = true
			s.kindsSeen[v.kinds]++
			next := &node{steps: path, state: v.state, kinds: v.kinds, counts: v.counts}
			if strings.TrimSpace(strings.NewReplacer("true", "", "false", "").Replace(v.copies)) != "" {
				next.rank = 2 // a caller holds a copy that the next call can make wrong
			}
			switch key := v.kinds + v.copies; {
			case len(path) == s.MaxLen:
			case len(v.seen) > 1 && !met:
				close = append(close, next)
			default:
				s.levels[len(path)] = append(s.levels[len(path)], next)
				if only == nil && !s.probed[key] {
					s.probed[key] = true
					probes = append(probes, next)
				}
			}
		}
		s.mu.Unlock()
	}
	if only == nil {
		s.planRaces(n, good)
	}
	return close
}

// reusesOld picks calls that send a tag from an earlier answer or the exact bytes of an earlier message.
func reusesOld(st Step) bool {
	if st.Again != nil {
		return true
	}
	for _, v := range st.Args {
		if v.From != nil && strings.HasPrefix(v.From.Output, "header:") {
			return true
		}
	}
	return false
}

func argsKey(st Step) string {
	var lits []string
	for k, v := range st.Args {
		if v.Lit != nil {
			lits = append(lits, k+"="+text(v.Lit))
		}
	}
	sort.Strings(lits)
	return st.Call + strings.Join(lits, ",")
}

// planRaces picks pairs that touch the same subject. A rule that says "once" asks for the same call
// twice; a rule that says "final" asks for the call that ends something beside the call it must stop.
// Other pairs of changing calls wait until those are done.
func (s *search) planRaces(n *node, good []done) {
	if len(n.steps)+2 > s.MaxLen || len(n.steps) == 0 {
		return
	}
	add := func(rule string, a, b Step) {
		key := argsKey(a) + "+" + argsKey(b)
		if rule == "" {
			if key = a.Call + "+" + b.Call; b.Call < a.Call {
				key = b.Call + "+" + a.Call
			}
		}
		if s.raceSeen[rule+"|"+key] {
			return
		}
		s.raceSeen[rule+"|"+key] = true
		r := &race{prefix: cloneSteps(n.steps), a: cloneStep(a), b: cloneStep(b), rule: rule, names: a.Call + " + " + b.Call}
		if rule == "" {
			s.races = append(s.races, r)
			return
		}
		at := slices.IndexFunc(s.races, func(x *race) bool { return x.rule == "" })
		if at < 0 {
			at = len(s.races)
		}
		s.races = slices.Insert(s.races, at, r)
	}
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, r := range s.Rules.Rules {
		for _, a := range good {
			if r.Kind == rules.Once && a.made[r.Event] > 0 {
				add(r.ID, a.step, a.step)
			}
			if r.Kind == rules.Final && r.Never != nil && a.made[r.Never.Type] > 0 {
				for _, b := range good {
					if b.made[r.After.Type] > 0 && a.reach&b.reach != 0 {
						add(r.ID, a.step, b.step)
					}
				}
			}
		}
	}
	for i, a := range good {
		for _, b := range good[i:] {
			if a.reach&b.reach != 0 {
				add("", a.step, b.step)
			}
		}
	}
}

func (s *search) raceOnce() bool {
	s.mu.Lock()
	if len(s.races) == 0 || s.ctx.Err() != nil {
		s.mu.Unlock()
		return false
	}
	r := s.races[0]
	if r.rule == "" && !s.walked && !s.half() {
		s.mu.Unlock()
		return false
	}
	s.races = s.races[1:]
	s.mu.Unlock()
	s.runRace(r)
	return true
}

func (s *search) runRace(r *race) {
	s.mu.Lock()
	proved := r.rule != "" && slices.ContainsFunc(s.findings, func(f *Finding) bool { return f.Race != nil && f.Race.Calls == r.names && f.Rule.ID == r.rule })
	s.mu.Unlock()
	if proved {
		return
	}
	steps := append(cloneSteps(r.prefix), r.a, r.b)
	// What already breaks when the two are sent one after the other is not a race.
	known := map[string]bool{}
	for _, order := range [][]Step{steps, append(cloneSteps(r.prefix), r.b, r.a)} {
		if _, v, err := s.attempt(s.ctx, Sequence{Steps: order}); err == nil {
			for _, x := range v.violations {
				known[x.Rule.ID] = true
			}
		}
	}
	q := Sequence{Steps: steps, Together: true}
	var mu sync.Mutex
	broke := map[string]int{}
	first := map[string]Violation{}
	tries := 0
	var wg sync.WaitGroup
	left := atomic.Int64{}
	left.Store(int64(s.Tries))
	for range s.Workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for left.Add(-1) >= 0 && s.ctx.Err() == nil {
				_, v, err := s.attempt(s.ctx, q)
				if err != nil {
					continue
				}
				s.sequences.Add(1)
				mu.Lock()
				tries++
				for _, x := range v.violations {
					if !known[x.Rule.ID] {
						broke[x.Rule.ID]++
						first[x.Rule.ID] = x
					}
				}
				mu.Unlock()
			}
		}()
	}
	wg.Wait()
	if tries == 0 {
		return
	}
	s.mu.Lock()
	if len(broke) == 0 {
		s.rates = append(s.rates, Rate{Calls: r.names, Rule: r.rule, Tries: tries})
	}
	for id, n := range broke {
		s.rates = append(s.rates, Rate{r.names, id, n, tries})
	}
	s.mu.Unlock()
	for _, id := range slices.Sorted(maps.Keys(broke)) {
		s.proveNow(q, q, first[id], &Rate{r.names, id, broke[id], tries}, r.a.Call+"+"+r.b.Call)
	}
}

func (s *search) suspect(short, full Sequence, vs []Violation, last string) {
	for _, v := range vs {
		key := v.Rule.ID + "|" + last
		s.mu.Lock()
		first := !s.pending[key]
		s.pending[key] = true
		s.mu.Unlock()
		if first {
			s.proofs.Add(1)
			go func() {
				defer s.proofs.Done()
				s.proveNow(short, full, v, nil, last)
			}()
		}
	}
}

// A race proof sends hundreds of pairs for each step it tries to remove; a slow machine needs the room.
const proofTime = 30 * time.Second

func (s *search) proveNow(short, full Sequence, v Violation, rate *Rate, last string) {
	s.mu.Lock()
	lock := s.proving[v.Rule.ID]
	if lock == nil {
		lock = &sync.Mutex{}
		s.proving[v.Rule.ID] = lock
	}
	s.mu.Unlock()
	lock.Lock()
	defer lock.Unlock()

	// A proof that was started may finish after the search time is up.
	ctx, cancel := context.WithTimeout(context.WithoutCancel(s.ctx), proofTime)
	defer cancel()
	seenAt := time.Since(s.started)
	f, err := s.prove(ctx, short, v.Rule.ID)
	if f == nil && err == nil && len(full.Steps) > len(short.Steps) {
		f, err = s.prove(ctx, full, v.Rule.ID)
	}
	if f == nil {
		why := "It did not repeat on fresh sessions."
		if err != nil {
			why = "The proof was cut off: " + reason(err)
		}
		s.mu.Lock()
		s.unproved = append(s.unproved, Unproved{v.Rule.ID, v.Text, why})
		s.mu.Unlock()
		s.report("unproved", Unproved{v.Rule.ID, v.Text, why})
		return
	}
	f.Race = rate
	f.FoundMS = seenAt.Milliseconds()
	s.mu.Lock()
	defer s.mu.Unlock()
	for _, o := range s.findings {
		if o.Rule.ID != f.Rule.ID {
			continue
		}
		if way := f.way(); way != o.way() && !slices.Contains(o.Ways, way) {
			o.Ways = append(o.Ways, way)
			s.report("way", map[string]any{"n": o.N, "way": way})
		}
		return
	}
	f.N = len(s.findings) + 1
	s.findings = append(s.findings, f)
	s.report("finding", f)
}

func reason(err error) string {
	if errors.Is(err, context.DeadlineExceeded) || errors.Is(err, context.Canceled) {
		return "no time left."
	}
	return err.Error()
}

// tryHint runs a suggested sequence before the search and judges it after every accepted call.
func (s *search) tryHint(steps []rules.EverydayStep) {
	w := s.newWorld()
	for _, written := range steps {
		st, ok := w.bind(written)
		if !ok {
			return
		}
		r, err := w.run(s.ctx, st)
		if err != nil {
			return
		}
		s.sequences.Add(1)
		s.note(st, r.ex.Status, r.ex.ok())
		if !r.ex.ok() {
			continue
		}
		v, err := w.judge(s.ctx)
		if err != nil {
			return
		}
		if len(v.violations) > 0 {
			s.mu.Lock()
			s.hinted = append(s.hinted, v.violations[0].Rule.ID)
			s.mu.Unlock()
			s.suspect(w.sequence(), w.sequence(), v.violations, st.Call)
			return
		}
	}
}

// Random is the comparison: random people make random calls in a random order, with the same judge.
type Random struct {
	Calls     int64    `json:"calls"`
	Sequences int      `json:"sequences"`
	Millis    int64    `json:"ms"`
	Broken    []Broken `json:"broken"`
}

type Broken struct {
	Rule  string `json:"rule"`
	Text  string `json:"text"`
	Calls int64  `json:"after_calls"`
	MS    int64  `json:"after_ms"`
}

func (e *Engine) Random(ctx context.Context, calls int64, limit time.Duration) Random {
	ctx, cancel := context.WithTimeout(ctx, limit)
	defer cancel()
	began, first := time.Now(), e.Calls()
	out := Random{Broken: []Broken{}}
	var mu sync.Mutex
	var wg sync.WaitGroup
	seen := map[string]bool{}
	for n := range e.Workers {
		rng := rand.New(rand.NewPCG(e.Seed, uint64(n)))
		wg.Add(1)
		go func() {
			defer wg.Done()
			for ctx.Err() == nil && e.Calls()-first < calls {
				w := e.newWorld()
				// Only accepted calls count towards the length, as in the search.
				for good, sent := 0, 0; good < e.MaxLen && sent < 10*e.MaxLen && ctx.Err() == nil; sent++ {
					op, who := e.Doc.Ops[rng.IntN(len(e.Doc.Ops))], e.Actors[rng.IntN(len(e.Actors))]
					all := w.stepsFor(op, who)
					if len(all) == 0 {
						continue
					}
					r, err := w.run(ctx, all[rng.IntN(len(all))])
					if err != nil {
						break
					}
					if !r.ex.ok() {
						continue
					}
					good++
					v, err := w.judge(ctx)
					if err != nil {
						break
					}
					mu.Lock()
					for _, x := range v.violations {
						if !seen[x.Rule.ID] && !x.Rule.Suggested {
							seen[x.Rule.ID] = true
							out.Broken = append(out.Broken, Broken{x.Rule.ID, x.Rule.Text, e.Calls() - first, time.Since(began).Milliseconds()})
						}
					}
					mu.Unlock()
					if len(v.violations) > 0 {
						break
					}
				}
				mu.Lock()
				out.Sequences++
				mu.Unlock()
			}
		}()
	}
	wg.Wait()
	out.Calls, out.Millis = e.Calls()-first, time.Since(began).Milliseconds()
	return out
}

// EverydayResult says whether a path that must keep working still works.
type EverydayResult struct {
	Name  string     `json:"name"`
	Works bool       `json:"works"`
	Why   string     `json:"why,omitempty"`
	Steps []StepView `json:"steps"`
}

func (e *Engine) Everyday(ctx context.Context) []EverydayResult {
	out := []EverydayResult{}
	for _, p := range e.Rules.Everyday {
		w := e.newWorld()
		r := EverydayResult{Name: p.Name}
		for i, st := range p.Steps {
			s, ok := w.bind(st)
			if !ok {
				r.Why = fmt.Sprintf("Step %d (%s) had no value to work with.", i+1, st.Call)
				break
			}
			res, err := w.run(ctx, s)
			if err != nil {
				r.Why = err.Error()
				break
			}
			if !res.ex.ok() {
				r.Why = fmt.Sprintf("Step %d (%s) was answered with %d.", i+1, st.Call, res.ex.Status)
				break
			}
		}
		if r.Why == "" {
			v, err := w.judge(ctx)
			switch {
			case err != nil:
				r.Why = err.Error()
			case len(v.seen) == 0 || !holds(v.seen[0].now, p.Then):
				r.Why = "The session does not show the expected result."
			default:
				r.Works = true
			}
		}
		r.Steps = w.views()
		out = append(out, r)
	}
	return out
}

// bind turns a written step into a call: written values as given, the rest from earlier answers.
func (w *world) bind(st rules.EverydayStep) (Step, bool) {
	op, who := w.e.Doc.Op(st.Call), w.e.actors[st.Who]
	if op == nil || who == nil {
		return Step{}, false
	}
	best, extra := Step{}, -1
	for _, s := range w.stepsFor(op, who) {
		fits, more := true, 0
		for _, in := range op.Inputs {
			v, given := s.Args[in.Key()]
			want, written := st.With[in.Path]
			switch {
			case written && want == "mail":
				fits = fits && v.Mail != nil
			case written:
				fits = fits && given && (text(v.Lit) == text(want) || (v.From != nil && want == "seen"))
			case given && !in.Required:
				more++
			}
		}
		if fits && (extra < 0 || more < extra) {
			best, extra = s, more
		}
	}
	return best, extra >= 0
}
