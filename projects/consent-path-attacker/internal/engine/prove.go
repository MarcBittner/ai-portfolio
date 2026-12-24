package engine

import (
	"context"
	"errors"
	"slices"
)

// attempt runs a sequence once on fresh subjects and lets the judge look.
func (e *Engine) attempt(ctx context.Context, q Sequence) (*world, *verdict, error) {
	w := e.newWorld()
	single := len(q.Steps)
	if q.Together {
		single -= 2
	}
	for _, s := range q.Steps[:single] {
		if _, err := w.run(ctx, s); err != nil {
			return w, nil, err
		}
	}
	if q.Together {
		if err := w.runTogether(ctx, q.Steps[single], q.Steps[single+1]); err != nil {
			return w, nil, err
		}
	}
	v, err := w.judge(ctx)
	return w, v, err
}

func (v *verdict) breaks(rule string) *Violation {
	for i := range v.violations {
		if v.violations[i].Rule.ID == rule {
			return &v.violations[i]
		}
	}
	return nil
}

type hit struct {
	w     *world
	v     *verdict
	what  Violation
	tries int
}

// reproduce runs a sequence until the rule breaks: once, or up to Tries times when two calls race.
func (e *Engine) reproduce(ctx context.Context, q Sequence, rule string) (*hit, error) {
	tries := 1
	if q.Together {
		tries = e.Tries
	}
	for n := 1; n <= tries; n++ {
		w, v, err := e.attempt(ctx, q)
		if ctx.Err() != nil {
			return nil, ctx.Err()
		}
		if errors.Is(err, errNoValue) {
			return nil, nil
		}
		if err != nil {
			return nil, err
		}
		if x := v.breaks(rule); x != nil {
			return &hit{w, v, *x, n}, nil
		}
	}
	return nil, nil
}

// without removes steps, and every step that needs a value from them.
func without(q Sequence, drop []int) (Sequence, bool) {
	gone := map[int]bool{}
	for _, i := range drop {
		gone[i] = true
	}
	index := map[int]int{}
	out := Sequence{Together: q.Together}
	for i, s := range cloneSteps(q.Steps) {
		lost := gone[i]
		move := func(src *Source) *Source {
			if src == nil {
				return nil
			}
			if gone[src.Step] {
				lost = true
				return src
			}
			return &Source{index[src.Step], src.Output}
		}
		s.Cred = move(s.Cred)
		for k, v := range s.Args {
			v.From, v.Mail = move(v.From), move(v.Mail)
			s.Args[k] = v
		}
		if s.Again != nil {
			if gone[*s.Again] {
				lost = true
			} else {
				n := index[*s.Again]
				s.Again = &n
			}
		}
		if lost {
			if q.Together && i >= len(q.Steps)-2 {
				return q, false
			}
			gone[i] = true
			continue
		}
		index[i] = len(out.Steps)
		out.Steps = append(out.Steps, s)
	}
	return out, len(out.Steps) > 0 && len(out.Steps) < len(q.Steps)
}

// shrink is delta debugging: drop halves, then smaller parts, then single steps, then optional values.
func (e *Engine) shrink(ctx context.Context, q Sequence, rule string) (Sequence, error) {
	try := func(c Sequence) (bool, error) {
		h, err := e.reproduce(ctx, c, rule)
		return h != nil, err
	}
	for size := max(1, len(q.Steps)/2); size >= 1; {
		cut := false
		for from := len(q.Steps) - size; from >= 0; from-- {
			var drop []int
			for i := from; i < from+size; i++ {
				drop = append(drop, i)
			}
			c, ok := without(q, drop)
			if !ok {
				continue
			}
			broke, err := try(c)
			if err != nil {
				return q, err
			}
			if broke {
				q, cut = c, true
				break
			}
		}
		if cut {
			size = max(1, min(size, len(q.Steps)/2))
		} else {
			size /= 2
		}
	}
	for i := range q.Steps {
		op := e.Doc.Op(q.Steps[i].Call)
		for _, in := range op.Inputs {
			if _, given := q.Steps[i].Args[in.Key()]; !given || in.Required {
				continue
			}
			c := Sequence{Steps: cloneSteps(q.Steps), Together: q.Together}
			delete(c.Steps[i].Args, in.Key())
			broke, err := try(c)
			if err != nil {
				return q, err
			}
			if broke {
				q = c
			}
		}
	}
	return e.startLate(ctx, q, rule)
}

// startLate moves each start to just before its first use, so that a reader meets one child at a time.
func (e *Engine) startLate(ctx context.Context, q Sequence, rule string) (Sequence, error) {
	last := len(q.Steps) - 1
	if q.Together {
		last--
	}
	for i := last - 1; i >= 0; i-- {
		if q.Steps[i].Call != e.Rules.Judge.StartedBy {
			continue
		}
		first := slices.IndexFunc(q.Steps[i+1:], func(s Step) bool { return uses(s, i) })
		if first <= 0 {
			continue
		}
		c := moveStep(q, i, min(i+first, last-1))
		h, err := e.reproduce(ctx, c, rule)
		if err != nil {
			return q, err
		}
		if h != nil {
			q = c
		}
	}
	return q, nil
}

func uses(s Step, i int) bool {
	if (s.Cred != nil && s.Cred.Step == i) || (s.Again != nil && *s.Again == i) {
		return true
	}
	for _, v := range s.Args {
		if (v.From != nil && v.From.Step == i) || (v.Mail != nil && v.Mail.Step == i) {
			return true
		}
	}
	return false
}

func moveStep(q Sequence, from, to int) Sequence {
	order := make([]int, 0, len(q.Steps))
	for i := range q.Steps {
		if i != from {
			order = append(order, i)
		}
	}
	order = slices.Insert(order, to, from)
	index := map[int]int{}
	for n, old := range order {
		index[old] = n
	}
	steps := cloneSteps(q.Steps)
	out := Sequence{Together: q.Together}
	move := func(src *Source) *Source {
		if src == nil {
			return nil
		}
		return &Source{index[src.Step], src.Output}
	}
	for _, old := range order {
		s := steps[old]
		s.Cred = move(s.Cred)
		for k, v := range s.Args {
			v.From, v.Mail = move(v.From), move(v.Mail)
			s.Args[k] = v
		}
		if s.Again != nil {
			n := index[*s.Again]
			s.Again = &n
		}
		out.Steps = append(out.Steps, s)
	}
	return out
}

// Replay is one more run of a proof on fresh subjects.
type Replay struct {
	Broke bool `json:"broke"`
	Tries int  `json:"tries"`
}

// prove shrinks a sequence and replays it three times. It returns nil when the result does not repeat.
func (e *Engine) prove(ctx context.Context, q Sequence, rule string) (*Finding, error) {
	h, err := e.reproduce(ctx, q, rule)
	if h == nil || err != nil {
		return nil, err
	}
	if q, err = e.shrink(ctx, q, rule); err != nil {
		return nil, err
	}
	var replays []Replay
	for range 3 {
		if h, err = e.reproduce(ctx, q, rule); err != nil {
			return nil, err
		}
		if h == nil {
			return nil, nil
		}
		replays = append(replays, Replay{true, h.tries})
	}
	f := e.finding(q, h)
	f.Replays = replays
	return f, nil
}
