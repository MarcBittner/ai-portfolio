package engine

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"sync"
	"sync/atomic"
	"time"

	"consentpath/internal/rules"
)

// StepView is one call that was really sent, with its answer.
type StepView struct {
	N        int       `json:"n"`
	Who      string    `json:"who"`
	Call     string    `json:"call"`
	Summary  string    `json:"summary"`
	With     []string  `json:"with,omitempty"`
	Mail     *Exchange `json:"mail,omitempty"`
	Exchange Exchange  `json:"exchange"`
	Together bool      `json:"together,omitempty"`
}

// Look is what the judge read after the sequence, for one subject.
type Look struct {
	Subject string   `json:"subject"`
	Read    Exchange `json:"read"`
	Events  Exchange `json:"events"`
}

type Finding struct {
	N       int         `json:"n"`
	Rule    *rules.Rule `json:"rule"`
	Text    string      `json:"text"`
	Steps   []StepView  `json:"steps"`
	Judge   []Look      `json:"judge"`
	Race    *Rate       `json:"race,omitempty"`
	Replays []Replay    `json:"replays"`
	FoundMS int64       `json:"found_ms"`
	Ways    []string    `json:"ways"` // other proved ways to break the same rule
	Proof   Proof       `json:"proof"`
	GoTest  string      `json:"go_test"`
	Curl    string      `json:"curl"`
}

// Proof is the machine form of a finding. It can be sent again against another build.
type Proof struct {
	Rule     string   `json:"rule"`
	Sequence Sequence `json:"sequence"`
	Expect   []int    `json:"expect"` // status of each step when the rule broke
}

// way names the last call, or the last two when they are sent at once.
func (f *Finding) way() string {
	last := f.Steps[len(f.Steps)-1]
	if f.Proof.Sequence.Together {
		return f.Steps[len(f.Steps)-2].Summary + " and " + last.Summary + ", at the same moment"
	}
	return last.Who + ": " + last.Summary
}

func (e *Engine) hide(x Exchange) Exchange {
	h := make(map[string]string, len(x.Headers))
	for k, v := range x.Headers {
		h[k] = e.Secrets.Hide(v)
	}
	x.Headers, x.Path = h, e.Secrets.Hide(x.Path)
	x.Body, x.Answer = e.Secrets.Hide(x.Body), e.Secrets.Hide(x.Answer)
	return x
}

func (w *world) views() []StepView {
	out := []StepView{}
	for i, r := range w.steps {
		out = append(out, w.view(i, r))
	}
	return out
}

func (w *world) view(i int, r result) StepView {
	op := w.e.Doc.Op(r.step.Call)
	v := StepView{N: i + 1, Who: w.who(r.step), Call: r.step.Call, Summary: op.Summary, Exchange: w.e.hide(r.ex)}
	if r.mail != nil {
		m := w.e.hide(*r.mail)
		v.Mail = &m
	}
	if r.step.Again != nil {
		v.With = []string{fmt.Sprintf("the exact message of step %d once more", *r.step.Again+1)}
		return v
	}
	for _, in := range op.Inputs {
		a, ok := r.step.Args[in.Key()]
		switch {
		case !ok:
		case a.From != nil:
			from := fmt.Sprintf("%s from step %d", in.Path, a.From.Step+1)
			if owner := w.childOf(a.From.Step); owner != "" {
				from += " (" + owner + ")"
			}
			v.With = append(v.With, from)
		case a.Mail != nil:
			v.With = append(v.With, in.Path+" from the mail")
		default:
			v.With = append(v.With, fmt.Sprintf("%s: %v", in.Path, a.Lit))
		}
	}
	return v
}

func (w *world) childOf(step int) string {
	t := w.steps[step].touches
	for i, s := range w.subjects {
		if t == 1<<i {
			return s.label
		}
	}
	return ""
}

func (e *Engine) finding(q Sequence, h *hit) *Finding {
	f := &Finding{Ways: []string{}, Rule: h.what.Rule, Text: h.what.Text, Steps: h.w.views(), Proof: Proof{Rule: h.what.Rule.ID, Sequence: q}}
	for i := range f.Steps {
		f.Steps[i].Together = q.Together && i >= len(f.Steps)-2
		f.Proof.Expect = append(f.Proof.Expect, h.w.steps[i].ex.Status)
	}
	for i, s := range h.w.subjects {
		f.Judge = append(f.Judge, Look{s.label, e.hide(h.v.seen[i].read), e.hide(h.v.seen[i].log)})
	}
	f.GoTest, f.Curl = h.w.goTest(q, h.what), h.w.curl(q, h.what)
	return f
}

type Covered struct {
	Call     string `json:"call"`
	Who      string `json:"who"`
	Tried    int    `json:"tried"`
	Accepted bool   `json:"accepted"`
}

type Coverage struct {
	Pairs        int       `json:"pairs"` // person and call
	PairsTried   int       `json:"pairs_tried"`
	NotTried     []string  `json:"pairs_not_tried"`
	NeverWorked  []string  `json:"calls_that_never_succeeded"`
	NoRule       []string  `json:"calls_without_a_rule"`
	RacesWaiting int       `json:"pairs_at_once_not_sent"`
	Complete     bool      `json:"every_state_up_to_max_length_seen"`
	MaxLength    int       `json:"max_length"`
	States       int       `json:"states"`
	Grid         []Covered `json:"grid"`
}

// Summary is the result of one search.
type Summary struct {
	Calls     int64       `json:"calls"`
	Sequences int64       `json:"sequences"`
	Millis    int64       `json:"ms"`
	NoAnswer  int64       `json:"calls_without_an_answer"`
	Coverage  Coverage    `json:"coverage"`
	Races     []Rate      `json:"races"`
	Findings  []*Finding  `json:"findings"`
	Suggested []*Finding  `json:"breaks_of_suggested_rules"`
	Unproved  []Unproved  `json:"seen_not_proved"`
	Model     *ModelCount `json:"model,omitempty"`
	hinted    []string
}

// ModelCount keeps what a model said apart from what the engine proved.
type ModelCount struct {
	Name      string `json:"name"`
	Suggested int    `json:"suggested"`
	Refused   int    `json:"refused"`
	Proved    int    `json:"proved"`
}

// CountModel adds what became of a model's suggestions: proved means that the engine reproduced it three times.
func (s *Summary) CountModel(name string, suggested, refused int) {
	s.Model = &ModelCount{Name: name, Suggested: suggested, Refused: refused, Proved: len(s.Suggested)}
	for _, id := range s.hinted {
		if slices.ContainsFunc(s.Findings, func(f *Finding) bool { return f.Rule.ID == id }) {
			s.Model.Proved++
		}
	}
}

type Progress struct {
	Calls     int64 `json:"calls"`
	Sequences int64 `json:"sequences"`
	PerSecond int64 `json:"per_second"`
	Millis    int64 `json:"ms"`
	Length    int64 `json:"length"`
	States    int   `json:"states"`
	Now       []Now `json:"now"`
}

// Search runs until the budget is used or there is nothing new left to try.
func (e *Engine) Search(ctx context.Context, budget time.Duration, hints [][]rules.EverydayStep, report func(string, any)) Summary {
	first := e.Calls()
	sctx, cancel := context.WithTimeout(ctx, budget)
	defer cancel()
	s := e.newSearch(sctx, report)
	s.half = func() bool {
		return time.Since(s.started) > budget/2 || (e.MaxCalls > 0 && e.Calls()-first > e.MaxCalls/2)
	}
	quit := make(chan struct{})
	go func() {
		tick := time.NewTicker(50 * time.Millisecond)
		defer tick.Stop()
		var before int64
		last := time.Now()
		for {
			select {
			case <-quit:
				return
			case <-tick.C:
			}
			calls := e.Calls() - first
			if e.MaxCalls > 0 && calls >= e.MaxCalls {
				cancel()
			}
			if time.Since(last) < 200*time.Millisecond {
				continue
			}
			p := Progress{Calls: calls, Sequences: s.sequences.Load(), Millis: time.Since(s.started).Milliseconds(), Length: s.depth.Load()}
			p.PerSecond = int64(float64(calls-before) / time.Since(last).Seconds())
			before, last = calls, time.Now()
			if now := e.now.Load(); now != nil {
				p.Now = *now
			}
			s.mu.Lock()
			p.States = len(s.states)
			s.mu.Unlock()
			report("progress", p)
		}
	}()
	complete := s.run(hints)
	close(quit)
	return s.summary(first, complete)
}

func (s *search) summary(first int64, complete bool) Summary {
	s.mu.Lock()
	defer s.mu.Unlock()
	out := Summary{
		Calls: s.Calls() - first, Sequences: s.sequences.Load(), Millis: time.Since(s.started).Milliseconds(), NoAnswer: s.broken.Load(),
		Races: append([]Rate{}, s.rates...), Findings: []*Finding{}, Suggested: []*Finding{}, Unproved: append([]Unproved{}, s.unproved...),
	}
	for _, f := range s.findings {
		if f.Rule.Suggested {
			out.Suggested = append(out.Suggested, f)
		} else {
			out.Findings = append(out.Findings, f)
		}
	}
	out.hinted = s.hinted
	c := Coverage{Complete: complete, MaxLength: s.MaxLen, States: len(s.states), RacesWaiting: len(s.races),
		NotTried: []string{}, NeverWorked: []string{}, NoRule: rules.Uncovered(s.Doc, s.Rules.Rules)}
	for _, op := range s.Doc.Ops {
		worked := false
		for _, a := range s.Actors {
			p := pair{op.ID, a.ID}
			c.Pairs++
			if s.tried[p] > 0 {
				c.PairsTried++
			} else {
				c.NotTried = append(c.NotTried, a.Name+": "+op.Summary)
			}
			worked = worked || s.accepted[p]
			c.Grid = append(c.Grid, Covered{op.ID, a.ID, s.tried[p], s.accepted[p]})
		}
		if !worked {
			c.NeverWorked = append(c.NeverWorked, op.ID)
		}
	}
	out.Coverage = c
	return out
}

// Recheck is the result of sending an old proof to a build again.
type Recheck struct {
	Rule   string     `json:"rule"`
	Text   string     `json:"text"`
	Broke  int        `json:"broke"`
	Tries  int        `json:"tries"`
	Valid  bool       `json:"valid"` // the calls before the last one still answered as they did
	Why    string     `json:"why,omitempty"`
	Steps  []StepView `json:"steps"`
	Judge  []Look     `json:"judge"`
	Record string     `json:"record"`
}

// Recheck sends a proof again: three times, or Tries pairs when two calls race.
func (e *Engine) Recheck(ctx context.Context, p Proof) (Recheck, error) {
	if err := e.checkProof(p); err != nil {
		return Recheck{}, err
	}
	out := Recheck{Rule: p.Rule, Valid: true}
	tries, last := 3, 1
	if p.Sequence.Together {
		tries, last = e.Tries, 2
	}
	var (
		mu    sync.Mutex
		wg    sync.WaitGroup
		left  atomic.Int64
		shown *world
		look  *verdict
		bad   error
	)
	left.Store(int64(tries))
	once := func() bool {
		w, v, err := e.attempt(ctx, p.Sequence)
		mu.Lock()
		defer mu.Unlock()
		if err != nil && !errors.Is(err, errNoValue) {
			bad = err
			return false
		}
		for i := range len(p.Sequence.Steps) - last {
			if i >= len(w.steps) || w.steps[i].ex.Status != p.Expect[i] {
				out.Valid, shown = false, w
				out.Why = fmt.Sprintf("Step %d no longer answers as it did, so the proof does not reach the rule.", i+1)
				return false
			}
		}
		if v == nil {
			out.Valid, shown, out.Why = false, w, "A step had no value to work with."
			return false
		}
		out.Tries++
		if x := v.breaks(p.Rule); x != nil {
			out.Broke++
			out.Text, shown, look = x.Text, w, v
		} else if shown == nil {
			shown, look = w, v
		}
		return true
	}
	for range e.Workers {
		wg.Add(1)
		go func() {
			defer wg.Done()
			for left.Add(-1) >= 0 && once() {
			}
		}()
	}
	wg.Wait()
	if bad != nil {
		return out, bad
	}
	out.Steps = shown.views()
	for i := range out.Steps {
		out.Steps[i].Together = p.Sequence.Together && i >= len(out.Steps)-2
	}
	if !out.Valid {
		return out, nil
	}
	for i, s := range shown.subjects {
		out.Judge = append(out.Judge, Look{s.label, e.hide(look.seen[i].read), e.hide(look.seen[i].log)})
	}
	out.Record = fmt.Sprintf("%d of %d", out.Broke, out.Tries)
	return out, nil
}

func (e *Engine) checkProof(p Proof) error {
	n := len(p.Sequence.Steps)
	if n == 0 || n != len(p.Expect) || (p.Sequence.Together && n < 2) {
		return fmt.Errorf("the proof file is not complete")
	}
	if !slices.ContainsFunc(e.Rules.Rules, func(r *rules.Rule) bool { return r.ID == p.Rule }) {
		return fmt.Errorf("the rules file has no rule %q", p.Rule)
	}
	for i, s := range p.Sequence.Steps {
		if e.Doc.Op(s.Call) == nil || e.actors[s.Who] == nil {
			return fmt.Errorf("step %d of the proof uses a call or a person that is not in the files", i+1)
		}
		srcs := []*Source{s.Cred}
		for _, v := range s.Args {
			srcs = append(srcs, v.From, v.Mail)
		}
		if s.Again != nil {
			srcs = append(srcs, &Source{Step: *s.Again})
		}
		for _, src := range srcs {
			if src != nil && (src.Step < 0 || src.Step >= i) {
				return fmt.Errorf("step %d of the proof uses a later answer", i+1)
			}
		}
	}
	return nil
}

// StepThrough sends a proof slowly and reports each call as it is answered. The pause is for the reader.
func (e *Engine) StepThrough(ctx context.Context, p Proof, pause time.Duration, report func(string, any)) error {
	if err := e.checkProof(p); err != nil {
		return err
	}
	wait := func() error {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-time.After(pause):
			return nil
		}
	}
	w, v, tries := e.newWorld(), (*verdict)(nil), 1
	if p.Sequence.Together {
		h, err := e.reproduce(ctx, p.Sequence, p.Rule)
		if err != nil {
			return err
		}
		if h != nil {
			w, v, tries = h.w, h.v, h.tries
		} else if w, v, err = e.attempt(ctx, p.Sequence); err != nil {
			return err
		} else {
			tries = e.Tries + 1
		}
		report("tries", map[string]any{"tries": tries, "broke": h != nil})
		for i, s := range w.views() {
			s.Together = i >= len(w.steps)-2
			report("step", s)
			if err := wait(); err != nil {
				return err
			}
		}
	} else {
		for i, s := range p.Sequence.Steps {
			r, err := w.run(ctx, s)
			if err != nil {
				return err
			}
			report("step", w.view(i, r))
			if err := wait(); err != nil {
				return err
			}
		}
		var err error
		if v, err = w.judge(ctx); err != nil {
			return err
		}
	}
	looks := []Look{}
	for i, s := range w.subjects {
		looks = append(looks, Look{s.label, e.hide(v.seen[i].read), e.hide(v.seen[i].log)})
	}
	verdict := map[string]any{"judge": looks, "broke": false}
	if x := v.breaks(p.Rule); x != nil {
		verdict["broke"], verdict["text"] = true, x.Text
	}
	report("verdict", verdict)
	return nil
}
